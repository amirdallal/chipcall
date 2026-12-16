"""The heavy-job queue, run as real hook processes against a temp state folder.

The two-session demo: two sessions want the one slot at once; the second waits or is told to retry
with its place kept, and gets the slot only after the first releases. A background run keeps its slot
until the process it started exits."""
import json
import subprocess
import sys
import time
import unittest

from helpers import FAST_QUEUE as FAST
from helpers import HOOKS, QueueCase, run_hook


class TwoSessions(QueueCase):
    def test_second_session_is_told_to_retry_and_keeps_its_place(self):
        self.assertIsNone(self.acquire("A", "a1"))
        started = time.time()
        reason = self.acquire("B", "b1")
        self.assertGreaterEqual(time.time() - started, 2.5)  # it waited before giving up
        self.assertIn("you are number 1 in line", reason)
        self.assertIn("retry the SAME command", reason)
        self.assertEqual(self.holders(), ["A/"])
        self.release("A", "a1")
        self.assertIsNone(self.acquire("B", "b2"))  # the retry gets the slot at once
        self.assertEqual(self.holders(), ["B/"])

    def test_two_sessions_at_the_same_moment_get_one_slot(self):
        for _ in range(3):  # a race shows up only sometimes, so run it a few times
            with self.subTest():
                (self.tmp / "queue" / "state.json").unlink(missing_ok=True)
                a, b = self.acquire_async("A", "a1"), self.acquire_async("B", "b1")
                results = sorted(r is None for r in (self.finish(a), self.finish(b)))
                self.assertEqual(results, [False, True], "exactly one granted, one told to retry")
                self.assertEqual(len(self.holders()), 1)

    def test_a_waiting_session_gets_the_slot_only_after_the_release(self):
        self.config({**FAST, "max_wait_seconds": 20})
        self.assertIsNone(self.acquire("A", "a1"))
        waiter = self.acquire_async("B", "b1")
        time.sleep(1.5)
        self.assertIsNone(waiter.poll(), "B must still be waiting while A holds the slot")
        released = time.time()
        self.release("A", "a1")
        self.assertIsNone(self.finish(waiter))
        self.assertLess(time.time() - released, 10)
        self.assertEqual(self.holders(), ["B/"])

    def test_first_come_first_served(self):
        self.config({**FAST, "max_wait_seconds": 6})
        self.assertIsNone(self.acquire("A", "a1"))
        b = self.acquire_async("B", "b1")
        time.sleep(0.8)
        c = self.acquire_async("C", "c1")
        time.sleep(0.8)
        self.release("A", "a1")
        self.assertIsNone(self.finish(b))
        self.assertIn("number 1 in line", self.finish(c))
        self.assertEqual(self.holders(), ["B/"])

    def test_a_denied_session_keeps_its_place_against_a_newcomer(self):
        self.config({**FAST, "max_wait_seconds": 1, "keep_place_seconds": 8})
        self.assertIsNone(self.acquire("A", "a1"))
        self.assertIsNotNone(self.acquire("B", "b1"))  # B waited, was denied, and left the hook
        self.config({**FAST, "max_wait_seconds": 1.5, "keep_place_seconds": 8})
        newcomer = self.acquire_async("C", "c1")
        time.sleep(0.5)
        self.release("A", "a1")  # the slot frees while B is between its deny and its retry
        self.assertIsNotNone(self.finish(newcomer), "C must not jump ahead of B")
        self.assertIsNone(self.acquire("B", "b2"))
        self.assertEqual(self.holders(), ["B/"])

    def test_while_the_lock_is_held_nobody_takes_a_slot(self):
        sys.path.insert(0, str(HOOKS))
        from _filelock import FileLock
        (self.tmp / "queue").mkdir()
        with FileLock(str(self.tmp / "queue" / "queue.lock")):
            waiter = self.acquire_async("A", "a1")
            time.sleep(2)
            self.assertIsNone(waiter.poll(), "the hook must block on the lock")
        self.assertIsNone(self.finish(waiter))
        self.assertEqual(self.holders(), ["A/"])

    def test_only_the_holder_releases(self):
        self.assertIsNone(self.acquire("A", "a1"))
        self.release("B", "a1")  # another session sends the holder's tool_use_id
        self.release("B", "b9")
        self.assertEqual(self.holders(), ["A/"])
        self.release("A", "a1")
        self.assertEqual(self.holders(), [])

    def test_a_subagent_is_its_own_owner(self):
        self.config({**FAST, "slots": 2})
        self.assertIsNone(self.acquire("A", "a1"))
        self.assertIsNone(self.acquire("A", "a2", agent_id="helper"))
        self.assertEqual(self.holders(), ["A/", "A/helper"])


class Leaks(QueueCase):
    def test_a_slot_with_no_post_tool_use_is_held_until_stop(self):  # P-14: the next call frees nothing
        self.assertIsNone(self.acquire("A", "a1"))  # no PostToolUse ever comes for a1
        self.assertIsNone(self.acquire("A", "a2", command="git status"))
        self.assertEqual(self.holders(), ["A/"])
        self.release("A", "x", mode="end")
        self.assertIsNone(self.acquire("B", "b1"))

    def test_post_tool_use_failure_and_stop_release(self):
        self.assertIsNone(self.acquire("A", "a1"))
        code, _, _ = run_hook("heavy_job_queue.py", self.payload("A", "a1", event="PostToolUseFailure"),
                              "release", env=self.env)
        self.assertEqual((code, self.holders()), (0, []))
        self.assertIsNone(self.acquire("A", "a2"))
        self.release("A", "x", mode="end")
        self.assertEqual(self.holders(), [])

    def test_expiry_is_the_backstop(self):
        self.config({**FAST, "foreground_margin_seconds": 0})
        self.assertIsNone(self.acquire("A", "a1", timeout=1000))  # a 1 s Bash timeout
        time.sleep(1.5)
        self.assertIsNone(self.acquire("B", "b1"))

    def test_a_broken_user_config_falls_back_to_the_defaults(self):
        (self.tmp / "heavy.json").write_text("{ not json", encoding="utf-8")
        code, out, err = run_hook("heavy_job_queue.py", self.payload("A", "a1"), "acquire", env=self.env)
        self.assertIn("using the defaults", err)
        self.assertEqual(self.holders(), ["A/"])  # the queue still works

    def test_light_commands_never_queue(self):
        self.assertIsNone(self.acquire("A", "a1"))
        for cmd in ("git status", 'git commit -m "fix npm test"', "grep -r vitest .", "ls build", "node build.js",
                    'python -c "print(\'test\')"', 'node -e "require(\'./test\')"', "python3 -c 'import build'",
                    'node --eval="x.test()"', 'py -3.11 -c "import test"'):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.acquire("B", "b-" + cmd[:3], command=cmd))
        self.assertEqual(self.holders(), ["A/"])

    def test_common_heavy_spellings_queue(self):
        sys.path.insert(0, str(HOOKS))
        import _heavy_config
        cfg = _heavy_config.load()
        for cmd in ("npx vitest run", "pnpm vitest run", "pnpm exec vitest", "bunx jest", "timeout 600 npm test",
                    "nice -n 10 npm test", "for p in a b; do npm test; done", "if npm test; then echo ok; fi",
                    "python -m pytest -q", "cargo build --release", 'bash -c "pnpm test:e2e"', "go test ./...",
                    "npm run build", "npm run build:prod", "python setup.py build", "python3 -m unittest",
                    "python3.11 -m pytest -q", "python3.9 -m unittest", "python3.11.exe -m pytest",
                    '"/opt/homebrew/opt/python@3.15/bin/python3.15" -m pytest -q',
                    '"%s" -m pytest' % sys.executable, "python -m coverage run -p -m pytest",
                    "python -m nox -e tests", "deno task -c deno.json test", "bun -c bunfig.toml test"):
            with self.subTest(cmd=cmd):
                self.assertTrue(_heavy_config.is_heavy(cmd, cfg), cmd)

    def test_a_timed_out_call_moved_to_the_background_keeps_its_slot(self):
        self.assertIsNone(self.acquire("A", "a1"))
        code, _, _ = run_hook("heavy_job_queue.py", {**self.payload("A", "a1", event="PostToolUse"),
                                                     "tool_response": {"backgroundTaskId": "t1"}},
                              "release", env=self.env)
        self.assertEqual((code, self.holders()), (0, ["A/"]))


HARNESS = """\
import json, subprocess, sys, time
command, payload, hook = sys.argv[1], sys.argv[2], sys.argv[3]
job = subprocess.Popen(command, shell=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)  # the session's shell starts the background job
time.sleep(1.0)
subprocess.run([sys.executable, hook, "release"], input=payload, text=True, check=True)
"""
SLEEPER = """\
import os, sys, time
while not os.path.exists(sys.argv[1]):
    time.sleep(0.1)
"""


class Background(QueueCase):
    def test_a_background_run_holds_its_slot_until_its_process_exits(self):
        (self.tmp / "harness.py").write_text(HARNESS, encoding="utf-8")
        (self.tmp / "slow_build.py").write_text(SLEEPER, encoding="utf-8")
        stop = self.tmp / "stop"
        self.addCleanup(lambda: (stop.write_text("", encoding="utf-8"), time.sleep(1)))  # end the job even on failure
        command = 'python "%s" "%s"' % (self.tmp / "slow_build.py", stop)
        command = command.replace("python", '"%s"' % sys.executable, 1)
        self.assertIsNone(self.acquire("A", "a1", command=command + " --build", bg=True))
        self.assertEqual(self.holders(), ["A/"], "%s must be heavy and take the slot" % sys.executable)
        payload = json.dumps(self.payload("A", "a1", command=command + " --build", bg=True, event="PostToolUse"))
        subprocess.run([sys.executable, str(self.tmp / "harness.py"), command + " --build", payload,
                        str(HOOKS / "heavy_job_queue.py")], env=self.env, check=True, timeout=60)
        state = json.loads((self.tmp / "queue" / "state.json").read_text(encoding="utf-8"))
        self.assertTrue(state["slots"]["a1"].get("pids"), "release must record the launched processes")
        self.assertIn("number 1 in line", self.acquire("B", "b1"))  # the job still runs
        stop.write_text("", encoding="utf-8")
        time.sleep(1.5)
        self.assertIsNone(self.acquire("B", "b2"))  # its processes exited: the slot is free
        self.assertEqual(self.holders(), ["B/"])


if __name__ == "__main__":
    unittest.main()
