"""Heavy-job queue repairs: each test is a way the queue once lost or wrongly granted a slot."""
import os
import threading
import time
import unittest

from helpers import FAST_QUEUE as FAST
from helpers import QueueCase, run_hook

import _filelock  # noqa: E402  (helpers put hooks/ on sys.path)
import _heavy_config  # noqa: E402
import _procs  # noqa: E402
import heavy_job_queue  # noqa: E402

UNSEEN = "npm test --no-process-has-this-cc11"  # a command no running process matches


class Expiry(QueueCase):
    def test_a_late_move_to_the_background_with_no_process_still_holds(self):
        self.assertIsNone(self.acquire("A", "a1", command=UNSEEN))
        state = self.state()
        state["slots"]["a1"]["granted"] -= 11 * 60  # it ran 11 minutes before its timeout moved it
        self.save_state(state)
        code, _, _ = run_hook("heavy_job_queue.py", {**self.payload("A", "a1", command=UNSEEN, event="PostToolUse"),
                                                     "tool_response": {"backgroundTaskId": "t1"}},
                              "release", env=self.env)
        self.assertEqual(code, 0)
        self.assertGreater(self.state()["slots"]["a1"]["expires"], time.time() + 60)
        self.assertIn("number 1 in line", self.acquire("B", "b1"))

    def test_a_process_with_no_start_time_gets_only_the_short_hold(self):
        self.assertIsNone(self.acquire("A", "a1"))
        saved = _procs.launched_pids, _procs.start_time, _procs.group_leaders
        self.addCleanup(lambda: setattr(_procs, "launched_pids", saved[0]) or
                        setattr(_procs, "start_time", saved[1]) or setattr(_procs, "group_leaders", saved[2]))
        _procs.launched_pids = lambda command: [os.getpid()]
        _procs.start_time = lambda pid: None  # `ps` failed: a reused pid could not be told apart
        _procs.group_leaders = lambda pids: []
        data = {**self.payload("A", "a1", bg=True, event="PostToolUse")}
        heavy_job_queue.release(data, _heavy_config.load(), str(self.tmp / "queue"))
        held = self.state()["slots"]["a1"]["expires"] - time.time()
        self.assertLess(held, 10 * 60 + 5, "an unverifiable pid must not hold for background_hold_minutes")


class BrokenState(QueueCase):
    def test_a_busy_lock_at_the_first_look_is_waited_out(self):
        self.config({**FAST, "max_wait_seconds": 20})
        (self.tmp / "queue").mkdir()
        lock = _filelock.FileLock(str(self.tmp / "queue" / "queue.lock"))
        lock.__enter__()
        timer = threading.Timer(6.5, lambda: lock.__exit__(None, None, None))  # longer than one lock wait
        timer.start()
        self.addCleanup(timer.join)
        code, out, err = run_hook("heavy_job_queue.py", self.payload("A", "a1"), "acquire", env=self.env)
        self.assertEqual((code, out.strip(), err.strip()), (0, "", ""))
        self.assertEqual(self.holders(), ["A/"], "the command must not run without a slot")

    def test_a_state_file_that_does_not_parse_is_kept_aside(self):
        self.assertIsNone(self.acquire("A", "a1"))
        broken = self.state_path().read_text(encoding="utf-8")[:-5]  # truncated
        self.state_path().write_text(broken, encoding="utf-8")
        code, _, err = run_hook("heavy_job_queue.py", self.payload("B", "b1"), "acquire", env=self.env)
        self.assertEqual(code, 0)
        self.assertIn("state.json.bad", err)
        bad = self.tmp / "queue" / "state.json.bad"
        self.assertEqual(bad.read_text(encoding="utf-8"), broken, "the unreadable file is kept, not overwritten")
        self.assertEqual(self.holders(), ["B/"])

    def test_a_bad_user_pattern_or_slots_value_keeps_the_queue_on(self):
        for cfg, extra in (({**FAST, "patterns": ["["]}, {}), ({**FAST, "slots": "two"}, {}),
                           (FAST, {"CHIPCALL_QUEUE_SLOTS": "two"})):
            with self.subTest(cfg=cfg, env=extra):
                self.state_path().unlink(missing_ok=True)
                self.config(cfg)
                env = {**self.env, **extra}
                code, _, err = run_hook("heavy_job_queue.py", self.payload("A", "a1"), "acquire", env=env)
                self.assertIn("heavy-job queue: ignoring", err)
                self.assertEqual((code, self.holders()), (0, ["A/"]), "the job must take a slot, not skip")

    def test_a_valid_user_config_with_extra_keys_is_kept(self):
        self.config({**FAST, "_comment": "slots for this laptop", "enabled": True, "slots": "2"})
        code, _, err = run_hook("heavy_job_queue.py", self.payload("A", "a1"), "acquire", env=self.env)
        self.assertEqual((code, err.strip()), (0, ""))
        self.assertIsNone(self.acquire("B", "b1"), "slots 2 from the user file applies")
        self.assertEqual(self.holders(), ["A/", "B/"])


class Line(QueueCase):
    def test_a_lapsed_place_goes_to_the_back_of_the_line(self):
        self.config({**FAST, "max_wait_seconds": 1, "keep_place_seconds": 8})
        self.assertIsNone(self.acquire("A", "a1"))
        self.assertIsNotNone(self.acquire("B", "b1"))
        self.assertIsNotNone(self.acquire("C", "c1"))
        state = self.state()
        state["tickets"]["B/"]["denied_at"] -= 45  # B's retry window ran out long ago; C's has not
        self.save_state(state)
        self.release("A", "a1")
        reason = self.acquire("B", "b2")
        self.assertIsNotNone(reason, "B's lapsed place must not put it ahead of C")
        self.assertIn("number 2 in line", reason)
        self.assertIsNone(self.acquire("C", "c2"))

    def test_a_sibling_with_a_longer_command_is_not_the_job(self):
        table = [(10, 1, "bash"), (20, 10, "npm test"), (30, 10, "npm test:other"), (99, 10, "hook")]
        self.assertEqual(_procs.launched_pids("npm test", table=table, me=99), [20])

    def test_the_state_file_does_not_keep_the_command(self):
        self.assertIsNone(self.acquire("A", "a1", command="DEMO_TOKEN=dummy npm test"))
        self.assertEqual(self.holders(), ["A/"])
        self.assertNotIn("DEMO_TOKEN", self.state_path().read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
