"""Shared helpers for the hook tests: run a hook as Claude Code would, a throwaway git repo, and a fake
`gh` on PATH that answers from a JSON file the test writes."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent.parent
HOOKS = REPO / "hooks"
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(HOOKS))

GH_STUB = textwrap.dedent("""\
    import json, os, sys
    args = sys.argv[1:]
    if args[:2] == ["repo", "view"]:  # the repository gh resolves: FAKE_GH_REPO, or a failure when unset
        if not os.environ.get("FAKE_GH_REPO"):
            sys.exit("fake gh: no repository here")
        name = os.environ["FAKE_GH_REPO"]
        print(json.dumps({"nameWithOwner": name, "url": "https://github.com/" + name}))
        sys.exit(0)
    if args[:2] != ["pr", "list"]:
        sys.exit("fake gh only knows `pr list`")
    branch = args[args.index("--head") + 1]
    with open(os.environ["FAKE_GH_STATE"], encoding="utf-8") as f:
        prs = json.load(f).get(branch, [])
    print(json.dumps(prs))
""")

# A fake `ssh` for GIT_SSH_COMMAND: `git@github.com:acme/x.git` is served from FAKE_SSH_ROOT/acme/x.git, so a
# remote can carry a GitHub URL for fetch and push while git talks to a local bare repo, offline.
SSH_STUB = textwrap.dedent("""\
    import os, shlex, subprocess, sys
    service, path = shlex.split(sys.argv[-1])
    root = os.environ["FAKE_SSH_ROOT"]
    sys.exit(subprocess.call(["git", service[4:], os.path.join(root, path.lstrip("/"))]))
""")


def run_hook(name, payload, *args, env=None, timeout=120):
    """Run hooks/<name> [args] with this payload on stdin; return (exit code, stdout, stderr)."""
    r = subprocess.run([sys.executable, str(HOOKS / name), *args],
                       input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def denied(stdout):
    """The deny reason a PreToolUse hook printed, or None when it allowed the call."""
    if not stdout.strip():
        return None
    out = json.loads(stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "deny", out
    return out["permissionDecisionReason"]


# Every test repo gets its own identity: a CI runner (or a fresh machine) has no global git user.
IDENTITY = ["-c", "user.name=Dev", "-c", "user.email=dev@example.com", "-c", "commit.gpgsign=false"]


def git(cwd, *args):
    r = subprocess.run(["git", *IDENTITY, "-C", str(cwd), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


class GitCase(unittest.TestCase):
    """A temp repo `acme-shop` with one commit, a lane worktree on branch t-12-cart, and a fake gh."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "acme-shop"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "dev@example.com")
        git(self.repo, "config", "user.name", "Dev")
        git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "README.md").write_text("acme-shop\n", encoding="utf-8")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "first")
        self.lane = self.tmp / "acme-shop-t-12"
        git(self.repo, "worktree", "add", "-q", "-b", "t-12-cart", str(self.lane))
        (self.lane / "cart.txt").write_text("cart\n", encoding="utf-8")
        git(self.lane, "add", "cart.txt")
        git(self.lane, "commit", "-q", "-m", "T-12 cart")  # the lane holds work no other branch has
        stub_dir = self.tmp / "bin"
        stub_dir.mkdir()
        (stub_dir / "fake_gh.py").write_text(GH_STUB, encoding="utf-8")
        if os.name == "nt":
            (stub_dir / "gh.cmd").write_text('@"%s" "%%~dp0fake_gh.py" %%*\r\n' % sys.executable, encoding="utf-8")
        else:
            stub = stub_dir / "gh"
            stub.write_text('#!/bin/sh\nexec "%s" "$(dirname "$0")/fake_gh.py" "$@"\n' % sys.executable)
            stub.chmod(0o755)
        (stub_dir / "fake_ssh.py").write_text(SSH_STUB, encoding="utf-8")
        self.state = self.tmp / "gh-state.json"
        self.set_prs({})
        ssh = '"%s" "%s"' % (sys.executable.replace("\\", "/"), (stub_dir / "fake_ssh.py").as_posix())
        self.env = {**os.environ, "PATH": str(stub_dir) + os.pathsep + os.environ.get("PATH", ""),
                    "FAKE_GH_STATE": str(self.state), "GIT_SSH_COMMAND": ssh, "GIT_SSH_VARIANT": "ssh",
                    "FAKE_SSH_ROOT": str(self.tmp / "ssh")}

    def github_remote(self, name, owner, branch="t-12-cart"):
        """Remote `name` at git@github.com:<owner>/acme-shop.git, served offline by the fake ssh from a bare
        repo that holds `branch`. Returns the bare repo's path."""
        bare = self.tmp / "ssh" / owner / "acme-shop.git"
        if not bare.exists():
            git(self.tmp, "init", "-q", "--bare", str(bare))
            git(self.repo, "push", "-q", str(bare), branch)
        git(self.repo, "remote", "add", name, "git@github.com:%s/acme-shop.git" % owner)
        return bare

    def tearDown(self):
        subprocess.run(["git", "-C", str(self.repo), "worktree", "prune"], capture_output=True)
        self._tmp.cleanup()

    def set_prs(self, by_branch):
        """by_branch: {"t-12-cart": [("OPEN", 7), ("MERGED", 5)]}. A PR's head is the branch's current tip
        unless a third item gives another commit."""
        def head(branch, item):
            if len(item) > 2:
                return item[2]
            r = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "--verify", "--quiet", branch],
                               capture_output=True, text=True)
            return r.stdout.strip() or "0" * 40
        data = {b: [{"number": it[1], "state": it[0], "url": "https://example.com/pr/%d" % it[1],
                     "headRefOid": head(b, it)} for it in prs]
                for b, prs in by_branch.items()}
        self.state.write_text(json.dumps(data), encoding="utf-8")

    def guard(self, command, cwd=None):
        """Run the lane guard on a Bash command; return the deny reason or None."""
        code, out, err = run_hook("lane_guard.py", {"tool_name": "Bash", "tool_input": {"command": command},
                                                    "cwd": str(cwd or self.repo), "session_id": "s1"},
                                  env=self.env)
        self.assertEqual(err.strip(), "", err)
        self.assertEqual(code, 0, err)
        return denied(out)

    def guard_tool(self, command, tool, cwd=None):
        """Like guard(), for another tool name (the hook also runs for the PowerShell tool)."""
        code, out, err = run_hook("lane_guard.py", {"tool_name": tool, "tool_input": {"command": command},
                                                    "cwd": str(cwd or self.repo), "session_id": "s1"},
                                  env=self.env)
        self.assertEqual(err.strip(), "", err)
        self.assertEqual(code, 0, err)
        return denied(out)

    def other_repo(self, name="other"):
        """A second repo with its own t-12-cart holding a commit this repo lacks; returns its path."""
        other = self.tmp / name
        other.mkdir()
        git(other, "init", "-q", "-b", "main")
        git(other, "commit", "-q", "--allow-empty", "-m", "other work")
        git(other, "branch", "t-12-cart")
        return other

    def lane_py(self, *args, cwd=None):
        r = subprocess.run([sys.executable, str(SCRIPTS / "lane.py"), *map(str, args)], capture_output=True,
                           text=True, env=self.env, cwd=str(cwd or self.tmp))
        return r.returncode, json.loads(r.stdout) if r.stdout.strip() else {}, r.stderr


# Short waits so the queue tests run in seconds.
FAST_QUEUE = {"slots": 1, "max_wait_seconds": 3, "poll_seconds": 0.2, "live_seconds": 2, "keep_place_seconds": 3}


class QueueCase(unittest.TestCase):
    """The heavy-job queue hook run as real processes against a temp state folder and a temp config."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)  # runs after any cleanup a test adds (last in, first out)
        self.tmp = Path(self._tmp.name)
        self.config(FAST_QUEUE)
        self.env = {**os.environ, "CHIPCALL_QUEUE_DIR": str(self.tmp / "queue"),
                    "CHIPCALL_HEAVY_CONFIG": str(self.tmp / "heavy.json")}

    def config(self, cfg):
        (self.tmp / "heavy.json").write_text(json.dumps(cfg), encoding="utf-8")

    def payload(self, session, use_id, command="npm test", bg=False, event="PreToolUse", timeout=None, **extra):
        ti = {"command": command, "run_in_background": bg, **({"timeout": timeout} if timeout else {})}
        return {"session_id": session, "tool_use_id": use_id, "hook_event_name": event, "tool_name": "Bash",
                "tool_input": ti, **extra}

    def acquire(self, session, use_id, **kw):
        code, out, err = run_hook("heavy_job_queue.py", self.payload(session, use_id, **kw), "acquire", env=self.env)
        self.assertEqual((code, err.strip()), (0, ""))
        return denied(out)

    def acquire_async(self, session, use_id, **kw):
        p = subprocess.Popen([sys.executable, str(HOOKS / "heavy_job_queue.py"), "acquire"], env=self.env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p.stdin.write(json.dumps(self.payload(session, use_id, **kw)))
        p.stdin.close()
        p.stdin = None  # closed by hand: communicate() must not touch it again (POSIX raises on a closed pipe)
        return p

    def finish(self, proc):
        out, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 0, err)
        return denied(out)

    def release(self, session, use_id, mode="release", **kw):
        code, _, err = run_hook("heavy_job_queue.py", self.payload(session, use_id, event="PostToolUse", **kw),
                                mode, env=self.env)
        self.assertEqual((code, err.strip()), (0, ""))

    def state_path(self):
        return self.tmp / "queue" / "state.json"

    def state(self):
        """The saved queue state; an empty one when no hook has saved any yet."""
        if not self.state_path().exists():
            return {"seq": 0, "slots": {}, "tickets": {}}
        return json.loads(self.state_path().read_text(encoding="utf-8"))

    def save_state(self, state):
        self.state_path().write_text(json.dumps(state), encoding="utf-8")

    def holders(self):
        return sorted(s["owner"] for s in self.state()["slots"].values())
