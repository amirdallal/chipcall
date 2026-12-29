"""Lane guard edge cases found by an outside review: shell forms that hid a delete, names it cannot read,
remote tips, tags, heredocs and paths."""
import os
import shutil
import unittest

from helpers import GitCase, git


class Spellings(GitCase):
    def setUp(self):
        super().setUp()
        self.set_prs({"t-12-cart": [("OPEN", 7)]})

    def test_shell_forms_do_not_hide_a_delete(self):
        for cmd in ("for b in t-12-cart; do git branch -D t-12-cart; done", "if true; then git branch -D t-12-cart; fi",
                    "{ git branch -D t-12-cart; }", "! git branch -D t-12-cart", "sudo -u dev git branch -D t-12-cart",
                    "timeout 60 git branch -D t-12-cart", "echo t-12-cart | xargs -n 1 git branch -D t-12-cart",
                    "echo x | xargs -I {} git branch -D t-12-cart", 'eval "git branch -D t-12-cart"'):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_names_it_cannot_read_say_so(self):
        for cmd in ("git branch -D $BRANCH", "git branch -D t-*", "git branch | xargs -n 1 git branch -D",
                    'git branch -D "t-12-cart'):
            with self.subTest(cmd=cmd):
                reason = self.guard(cmd)
                self.assertTrue(any(s in reason for s in ("not a literal name", "without a literal",
                                                          "unclosed quote")), reason)

    def test_cd_moves_the_check_to_the_other_repo(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})  # merged here, so a delete in this repo is allowed
        other = self.tmp / "other"
        other.mkdir()
        git(other, "init", "-q", "-b", "main")
        git(other, "commit", "-q", "--allow-empty", "-m", "other work")
        git(other, "branch", "t-12-cart")  # same name, different commits
        cmd = "cd %s && git branch -D t-12-cart" % str(other).replace("\\", "/")
        self.assertIn("is not available here", self.guard(cmd))  # checked in `other`, which lacks the PR head
        self.assertIsNone(self.guard("git branch -D t-12-cart"))
        self.assertIn("not literal", self.guard("cd $HOME && git branch -D t-12-cart"))

    def test_data_is_not_a_command(self):
        heredoc = "cat > notes.md <<EOF\ngit branch -D t-12-cart\nEOF\necho done"
        quoted = "git commit -F - <<'EOF'\nnpm test; git push origin :t-12-cart\nEOF"
        for cmd in (heredoc, quoted, "git branch -dr origin/t-12-cart"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)


class Repairs(GitCase):
    """Second outside review (two models): forms that hid a delete, and harmless commands it refused."""

    def setUp(self):
        super().setUp()
        self.set_prs({"t-12-cart": [("OPEN", 7)]})

    def test_force_delete_refspec_and_capitals_are_seen(self):  # G-01, G-02
        for cmd in ("git push origin +:t-12-cart", "git push origin +:refs/heads/t-12-cart", "git push -fd origin t-12-cart",
                    "Git branch -D t-12-cart", "GIT branch -D t-12-cart", "GIT worktree remove ../acme-shop-t-12"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_shell_flag_clusters_and_powershell_are_opened(self):  # G-04
        for cmd in ('bash -lc "git branch -D t-12-cart"', "sh -ec 'git branch -D t-12-cart'",
                    "bash -o pipefail -c 'git branch -D t-12-cart'", "zsh -c -l 'git branch -D t-12-cart'",
                    'powershell -Command "git branch -D t-12-cart"', 'pwsh -c "git branch -D t-12-cart"',
                    'powershell.exe -NoProfile -command git branch -D t-12-cart', 'cmd /c "git branch -D t-12-cart"',
                    "pwsh -EncodedCommand ZwBpAHQA"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)
        for cmd in ('pwsh -c "git status"', 'bash -lc "git log -1"'):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)

    def test_forms_that_change_the_repo_are_refused(self):  # G-03, P-08
        self.set_prs({"t-12-cart": [("MERGED", 7)]})  # a delete in this repo is allowed
        b = str(self.other_repo()).replace("\\", "/")
        self.assertIsNone(self.guard("git branch -D t-12-cart"))
        for cmd in ("git --git-dir=%s/.git branch -D t-12-cart" % b, "git --git-dir %s/.git branch -D t-12-cart" % b,
                    "GIT_DIR=%s/.git git branch -D t-12-cart" % b, "export GIT_DIR=%s/.git; git branch -D t-12-cart" % b,
                    "git --work-tree=%s branch -D t-12-cart" % b, "pushd %s && git branch -D t-12-cart" % b,
                    "(cd %s && true); git branch -D t-12-cart" % b, "bash -c 'cd %s'; git branch -D t-12-cart" % b):
            with self.subTest(cmd=cmd):
                self.assertIn("which repository", self.guard(cmd) or "", cmd)
        for cmd in ("git --git-dir=%s/.git log -1" % b, "(cd %s && git status)" % b, "pushd %s && ls" % b):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)

    def test_comments_printed_commands_and_dry_runs_pass(self):  # G-09, P-09
        for cmd in ("echo git branch -D t-12-cart", "printf '%s\\n' git push origin :t-12-cart",
                    "git push --dry-run origin :t-12-cart", "git push -n origin --delete t-12-cart",
                    "echo x # ; git branch -D t-12-cart"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)
        for cmd in ("find . -exec git branch -D t-12-cart \\;", "echo a#b; git branch -D t-12-cart"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        self.assertIsNone(self.guard("git branch -D t-12-cart # merged as #7"))

    def test_backslash_paths(self):  # G-10, P-10
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        native = str(self.lane).replace("/", "\\")
        self.assertIn("forward-slash path", self.guard("git worktree remove C:\\work\\acme-shop-t-12") or "")
        if os.name == "nt":  # PowerShell keeps a backslash; Git Bash's own shell would drop it
            self.assertIsNone(self.guard_tool("git worktree remove %s" % native, "PowerShell"))
            self.assertIsNone(self.guard_tool('git worktree remove "%s"' % native, "PowerShell"))
        self.assertIn("not a literal name", self.guard_tool("git branch -D `$b", "PowerShell") or "")


class AdvisorRound(GitCase):
    """Forms an advisor review of the repair diff found: deletes still hidden, and redirections refused."""

    def setUp(self):
        super().setUp()
        self.set_prs({"t-12-cart": [("OPEN", 7)]})

    def test_hidden_deletes_are_refused(self):
        d = "git branch -D t-12-cart"
        for cmd in ('echo "$(printf "x #y")" && ' + d, "git commit -m fix\\ #12 && " + d,
                    "git branch \\\n -D t-12-cart", "git push origin \\\n  --delete t-12-cart",
                    'x="$(%s)"' % d, "out=`%s`" % d, 'echo "%s" | bash' % d, "bash <<EOF\n%s\nEOF" % d,
                    'iex "%s"' % d, "bash -c \"bash -c \\\"bash -c '%s'\\\"\"" % d, "echo x <(%s)" % d,
                    "wc -l <<< abc\n" + d, "echo $((1<<n))\n" + d, 'wsl -d Ubuntu -- bash -lc "%s"' % d,
                    "git branch --del t-12-cart", "git push --del origin t-12-cart",
                    "git push --dry-run --no-dry-run origin :t-12-cart", "gh pr close 5 --delete-branch=true",
                    "gh pr close 5 -dc done"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_redirections_are_not_names(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        for cmd in ("git branch -D t-12-cart 2>&1", "git branch -d t-12-cart 2>/dev/null",
                    "git branch -D t-12-cart >/dev/null 2>&1 || true", "git branch -D t-12-cart &> log.txt",
                    "git worktree remove ../acme-shop-t-12 2>&1 | tail -3"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)
        self.assertIsNone(self.guard_tool("git branch -D t-12-cart 2>$null", "PowerShell"))

    def test_the_queue_still_sees_the_command_after_a_hash(self):
        import _shell
        for cmd in ("git commit -m fix\\ #12 && pnpm build", 'echo "$(printf "x #y")" && pnpm build'):
            with self.subTest(cmd=cmd):
                self.assertIn(["pnpm", "build"], _shell.segments(cmd))


class Tips(GitCase):
    def test_a_lane_inside_a_bigger_merged_pr_may_go(self):
        tip = git(self.lane, "rev-parse", "HEAD")
        (self.lane / "later.txt").write_text("x\n", encoding="utf-8")
        git(self.lane, "add", "later.txt")
        git(self.lane, "commit", "-q", "-m", "pushed and merged elsewhere")
        head = git(self.lane, "rev-parse", "HEAD")
        git(self.lane, "reset", "-q", "--hard", tip)  # the local branch is behind the merged head
        self.set_prs({"t-12-cart": [("MERGED", 7, head)]})
        self.assertIsNone(self.guard("git branch -D t-12-cart"))

    def test_an_unknown_merged_head_cannot_be_verified(self):
        self.set_prs({"t-12-cart": [("MERGED", 7, "1" * 40)]})
        self.assertIn("cannot verify", self.guard("git branch -D t-12-cart"))

    def test_remote_delete_compares_the_remote_tip(self):
        # P-07: a remote delete is checked only on the repository gh resolves, so origin is that repo
        origin = self.github_remote("origin", "acme")
        self.env["FAKE_GH_REPO"] = "acme/acme-shop"
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        self.assertIsNone(self.guard("git push origin --delete t-12-cart"))
        (self.lane / "after.txt").write_text("x\n", encoding="utf-8")
        git(self.lane, "add", "after.txt")
        git(self.lane, "commit", "-q", "-m", "pushed after the merge")
        git(self.lane, "push", "-q", str(origin), "t-12-cart")  # to the bare repo itself, not the push URL
        self.set_prs({"t-12-cart": [("MERGED", 7, git(self.repo, "rev-parse", "t-12-cart~1"))]})
        self.assertIn("did not merge", self.guard("git push origin --delete t-12-cart"))

    def test_deleting_a_tag_is_not_a_lane(self):
        origin = self.tmp / "origin.git"  # a bare name that is a local tag is checked against the remote's branches
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo, "remote", "add", "origin", str(origin))
        git(self.repo, "tag", "v1.0.0")
        self.assertIsNone(self.guard("git push --delete origin v1.0.0"))
        self.assertIsNone(self.guard("git push -o ci.skip origin :refs/tags/v1.0.0"))

    def test_worktree_paths_with_home_and_drive_forms(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        rel = "../" + self.lane.name
        self.assertIsNone(self.guard("git worktree remove %s" % rel))


class TheCommandItPointsAt(unittest.TestCase):
    """The refusal names a lane.py command the agent can run: never a bare `python` on Debian or Ubuntu."""

    def test_plain_name_when_path_finds_it(self):
        import lane_guard
        self.assertEqual(lane_guard.python_command("/usr/bin/python3", lambda n: "/usr/bin/" + n), "python3")
        self.assertEqual(lane_guard.python_command("C:\\Python312\\python.exe",
                                                   lambda n: "C:\\Python312\\python.exe"), "python")

    def test_a_versioned_name_is_kept_whole(self):
        import lane_guard
        self.assertEqual(lane_guard.python_command("/opt/py/bin/python3.12", lambda n: "/opt/py/bin/" + n),
                         "python3.12")

    def test_py_launcher_then_full_path_when_the_name_is_missing_or_the_store_stub(self):
        import lane_guard
        stub = "D:\\Local\\Microsoft\\WindowsApps\\python.exe"  # where the Store stub sits on PATH
        exe = "C:\\Program Files\\Python312\\python.exe"
        self.assertEqual(lane_guard.python_command(exe, lambda n: "C:\\Windows\\py.exe" if n == "py" else stub),
                         "py -3")
        self.assertEqual(lane_guard.python_command(exe, lambda n: stub), '"C:/Program Files/Python312/python.exe"')
        self.assertEqual(lane_guard.python_command("/opt/py/bin/python3.12", lambda n: None), "/opt/py/bin/python3.12")

    def test_no_executable_falls_back_to_a_name_on_path(self):
        import lane_guard
        self.assertEqual(lane_guard.python_command("", lambda n: "/usr/bin/python3" if n == "python3" else None),
                         "python3")
        self.assertEqual(lane_guard.python_command("", lambda n: "C:\\Py\\python.exe" if n == "python" else None),
                         "python")

    def test_a_script_path_with_a_space_stays_one_word(self):
        import shlex
        import lane_guard
        cmd = lane_guard.lane_command("python3", "/home/first last/.claude/kit/scripts/lane.py")
        self.assertEqual(shlex.split(cmd)[:3], ["python3", "/home/first last/.claude/kit/scripts/lane.py", "close"])
        self.assertIn('"%s"' % os.path.join(os.path.dirname(lane_guard.HERE), "scripts", "lane.py").replace("\\", "/"),
                      lane_guard.LANE)

    def test_the_refusal_names_a_python_this_machine_runs(self):
        import lane_guard
        cmd = lane_guard.python_command()
        self.assertTrue(lane_guard.LANE.startswith(cmd + " "), lane_guard.LANE)
        exe = "py" if cmd == "py -3" else cmd.strip('"')
        self.assertTrue(shutil.which(exe) or os.path.isfile(exe), lane_guard.LANE)


if __name__ == "__main__":
    unittest.main()
