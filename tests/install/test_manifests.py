"""The plugin and marketplace manifests point only at files that exist.

Run: python -m unittest discover -s tests/install
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = re.compile(r'\$\{CLAUDE_PLUGIN_ROOT\}/(hooks/[A-Za-z0-9_./-]+\.py)')


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class Manifests(unittest.TestCase):
    def test_plugin_manifest(self):
        m = load(".claude-plugin/plugin.json")
        self.assertEqual(m["name"], "chipcall")
        # MIT for the code, CC BY 4.0 for protocol/ (protocol/LICENSE): the plugin ships both.
        self.assertEqual(m["license"], "MIT AND CC-BY-4.0")
        self.assertIn("Creative Commons Attribution 4.0", (ROOT / "protocol" / "LICENSE").read_text(encoding="utf-8"))
        self.assertRegex(m["version"], r"^\d+\.\d+\.\d+$")

    def test_marketplace_lists_the_plugin_at_the_root(self):
        mk = load(".claude-plugin/marketplace.json")
        self.assertTrue(mk["owner"]["name"])
        entries = {p["name"]: p for p in mk["plugins"]}
        self.assertIn("chipcall", entries)
        entry = entries["chipcall"]
        self.assertEqual(entry["source"], "./")
        self.assertEqual(entry["version"], load(".claude-plugin/plugin.json")["version"])
        # With a plugin.json present, strict:false plus component fields makes the plugin fail to load.
        self.assertNotEqual(entry.get("strict"), False)
        for key in ("skills", "hooks", "commands", "agents"):
            self.assertNotIn(key, entry)

    def test_every_skill_folder_has_a_skill_file(self):
        skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(skills, ["chip-contract", "orchestrator"])
        for d in (ROOT / "skills").iterdir():
            if d.is_dir():
                self.assertTrue((d / "SKILL.md").is_file(), d.name)

    def test_every_hook_command_names_a_file_that_exists(self):
        hooks = load("hooks/hooks.json")["hooks"]
        seen = set()
        for event, groups in hooks.items():
            for group in groups:
                for h in group["hooks"]:
                    self.assertEqual(h["type"], "command")
                    found = SCRIPT.findall(h["command"])
                    self.assertTrue(found, f"{event}: no plugin script in {h['command']}")
                    self.assertGreater(h["timeout"], 0)
                    for rel in found:
                        self.assertTrue((ROOT / rel).is_file(), f"{event}: {rel} is missing")
                        seen.add(rel)
        self.assertEqual(seen, {"hooks/heavy_job_queue.py", "hooks/lane_guard.py"})

    def test_wiring_covers_the_events_the_hooks_need(self):
        hooks = load("hooks/hooks.json")["hooks"]
        self.assertEqual(
            set(hooks),
            {"PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop", "SubagentStop", "SessionEnd"})
        pre = [h["command"] for g in hooks["PreToolUse"] for h in g["hooks"]]
        self.assertTrue(any("lane_guard.py" in c for c in pre))
        self.assertTrue(any("heavy_job_queue.py" in c and "acquire" in c for c in pre))

    def test_each_event_runs_the_queue_mode_it_needs(self):
        # A wrong mode still exits 0 and prints nothing; only the mode word in the command shows it.
        hooks = load("hooks/hooks.json")["hooks"]
        want = {"PreToolUse": "acquire", "PostToolUse": "release", "PostToolUseFailure": "release",
                "Stop": "end", "SubagentStop": "end", "SessionEnd": "end"}
        for event, mode in want.items():
            queue = [h["command"] for g in hooks[event] for h in g["hooks"] if "heavy_job_queue.py" in h["command"]]
            self.assertEqual(len(queue), 1, event)
            self.assertEqual(set(re.findall(r'"\$S" (\w+)', queue[0])), {mode}, event)

    def test_hook_command_prefers_python3_then_python_then_py(self):
        hooks = load("hooks/hooks.json")["hooks"]
        for groups in hooks.values():
            for g in groups:
                for h in g["hooks"]:
                    c = h["command"]
                    self.assertLess(c.index("for c in python3 python;"), c.index("exec py -3"))
                    self.assertIn("PYTHONUTF8=1", c)
                    # One interpreter per call: pick with command -v, never by running Python to probe.
                    self.assertNotIn("-c 0", c)
                    self.assertIn("OFF", c)
                    self.assertTrue(c.rstrip().endswith("exit 0"), "no Python must not block the command")


@unittest.skipUnless(shutil.which("bash"), "needs bash, which Claude Code also uses to run the hook")
class CommandForm(unittest.TestCase):
    """Run the wired command text itself, as Claude Code does, with the plugin root in the environment."""

    def run_hook(self, event, stdin, index=-1, queue=None):
        cmd = load("hooks/hooks.json")["hooks"][event][0]["hooks"][index]["command"]
        if queue is None:
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            queue = tmp.name
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT), CHIPCALL_QUEUE_DIR=queue)
        # The full path, so Windows never picks the WSL launcher in System32 over Git Bash.
        return subprocess.run([shutil.which("bash"), "-c", cmd], input=stdin, capture_output=True,
                              text=True, encoding="utf-8", env=env, timeout=60)

    def test_lane_guard_command_runs_and_lets_a_light_command_through(self):
        payload = {"session_id": "s1", "tool_name": "Bash", "tool_input": {"command": "echo hi"}}
        r = self.run_hook("PreToolUse", json.dumps(payload), index=0)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("deny", r.stdout)
        self.assertEqual(r.stderr, "")

    def test_no_python_prints_one_warning_and_exits_zero(self):
        cmd = load("hooks/hooks.json")["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        bash = shutil.which("bash")
        # The usual PATH minus every folder that holds python3, python or py, so bash itself still starts.
        names = ("python3", "python", "py")
        keep = [d for d in os.environ.get("PATH", "").split(os.pathsep)
                if d and not any(shutil.which(n, path=d) for n in names)]
        env = dict(os.environ, PATH=os.pathsep.join(keep), CLAUDE_PLUGIN_ROOT=str(ROOT))
        self.assertIsNone(shutil.which("python3", path=env["PATH"]))
        self.assertIsNone(shutil.which("python", path=env["PATH"]))
        self.assertIsNone(shutil.which("py", path=env["PATH"]))
        r = subprocess.run([bash, "-c", cmd], input="{}", capture_output=True, text=True,
                           encoding="utf-8", env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn("lane guard", r.stderr)
        self.assertIn("Install Python 3", r.stderr)

    def test_stop_hook_runs_and_exits_zero(self):
        r = self.run_hook("Stop", json.dumps({"session_id": "s1"}))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_job_moved_to_the_background_keeps_its_slot_through_the_wired_hooks(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        call = {"session_id": "s1", "tool_name": "Bash", "tool_use_id": "t1",
                "tool_input": {"command": "python -m unittest discover"}}

        def slots():
            return json.loads((Path(tmp.name) / "state.json").read_text(encoding="utf-8"))["slots"]
        first = dict(call, tool_use_id="t0")
        self.run_hook("PreToolUse", json.dumps(first), queue=tmp.name)
        self.assertIn("t0", slots())
        self.run_hook("PostToolUseFailure", json.dumps(dict(first, hook_event_name="PostToolUseFailure")),
                      queue=tmp.name)
        self.assertNotIn("t0", slots(), "a failed call frees its slot")
        self.assertEqual(self.run_hook("PreToolUse", json.dumps(call), queue=tmp.name).returncode, 0)
        self.assertIn("t1", slots())
        moved = dict(call, hook_event_name="PostToolUse", tool_response={"backgroundTaskId": "b1"})
        self.assertEqual(self.run_hook("PostToolUse", json.dumps(moved), queue=tmp.name).returncode, 0)
        self.assertTrue(slots().get("t1", {}).get("bg"), "the job still runs, so its slot must stay")

    def test_acquire_hook_reads_stdin_and_lets_a_light_command_through(self):
        payload = {"session_id": "s1", "tool_name": "Bash", "tool_input": {"command": "echo hi"}}
        r = self.run_hook("PreToolUse", json.dumps(payload))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("deny", r.stdout)
        self.assertEqual(r.stderr, "")


if __name__ == "__main__":
    unittest.main()
