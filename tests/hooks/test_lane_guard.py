"""The lane guard: a worktree or branch is deleted only after its pull request MERGED.

Every test runs the real hook as a process on a throwaway repo, with a fake `gh` on PATH that answers
OPEN, MERGED or CLOSED from a file the test writes."""
import subprocess
import time
import unittest
from unittest import mock

from helpers import GitCase, git

import _prstate
import lane_guard


class LaneGuard(GitCase):
    def test_branch_delete_waits_for_merged(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        reason = self.guard("git branch -D t-12-cart")
        self.assertIn("PR #7 on this branch is still OPEN", reason)
        self.assertRegex(reason, r'"[^"]*/scripts/lane\.py" close --path <worktree>')
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        self.assertIsNone(self.guard("git branch -D t-12-cart"))

    def test_an_open_pr_wins_over_a_merged_one(self):
        self.set_prs({"t-12-cart": [("MERGED", 5), ("OPEN", 9)]})
        self.assertIn("PR #9 on this branch is still OPEN", self.guard("git push origin --delete t-12-cart"))

    def test_no_pr_and_closed_pr_are_refused(self):
        self.assertIn("no pull request was ever opened", self.guard("git branch -d t-12-cart"))
        self.set_prs({"t-12-cart": [("CLOSED", 3)]})
        self.assertIn("PR #3 is CLOSED, not MERGED", self.guard("git branch --delete t-12-cart"))

    def test_an_empty_branch_with_no_pr_may_go(self):
        git(self.repo, "branch", "t-13-empty")  # points at main: deleting it loses nothing
        self.assertIsNone(self.guard("git branch -D t-13-empty"))

    def test_worktree_remove_maps_the_path_to_its_branch(self):
        path = str(self.lane).replace("\\", "/")
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        self.assertIn("still OPEN", self.guard("git worktree remove --force %s" % path))
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        self.assertIsNone(self.guard("git worktree remove %s" % path))
        self.assertIn("does not list a worktree", self.guard("git worktree remove ../not-a-lane"))

    def test_commits_after_the_merge_are_protected(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        (self.lane / "more.txt").write_text("late\n", encoding="utf-8")
        git(self.lane, "add", "more.txt")
        git(self.lane, "commit", "-q", "-m", "after the merge")
        self.assertIn("commits that PR #7 did not merge", self.guard("git branch -D t-12-cart"))

    def test_every_delete_spelling_is_seen(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        for cmd in ("git push origin :t-12-cart", "git push -d origin t-12-cart",
                    "git push origin :refs/heads/t-12-cart", "git -C . branch -Df t-12-cart",
                    "cd x && git branch -D t-12-cart", "git status\ngit branch -D t-12-cart",
                    "echo a#b; git branch -D t-12-cart", 'bash -c "git branch -D t-12-cart"',
                    "/usr/bin/git.exe branch -D t-12-cart", "env FOO=1 git branch -D t-12-cart"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_names_it_cannot_check_are_refused(self):
        for cmd in ("git branch -D $BRANCH", "git branch | xargs git branch -D", "git branch -D t-*",
                    "git push --prune origin", "gh pr close 7 --delete-branch"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_ordinary_commands_pass(self):
        for cmd in ("git status", 'git commit -m "git branch -D t-12-cart"', "git branch -r -d origin/t-12-cart",
                    "git push origin t-12-cart", "git push --delete origin refs/tags/v1", "echo hi"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.guard(cmd), cmd)

    def test_uncommitted_files_keep_a_worktree(self):  # G-05, P-04
        path = str(self.lane).replace("\\", "/")
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        (self.lane / "draft.txt").write_text("unsaved\n", encoding="utf-8")
        self.assertIn("changed or untracked", self.guard("git worktree remove --force %s" % path) or "")
        empty = self.tmp / "acme-shop-t-13"
        git(self.repo, "worktree", "add", "-q", "-b", "t-13-empty", str(empty))  # no commits, no PR
        (empty / "notes.txt").write_text("x\n", encoding="utf-8")
        self.assertIn("changed or untracked", self.guard("git worktree remove --force %s"
                                                         % str(empty).replace("\\", "/")) or "")

    def test_two_branches_are_not_each_others_backup(self):  # P-03
        git(self.repo, "branch", "t-14-a", "t-12-cart")  # both hold the lane's commit; no PR on either
        git(self.repo, "branch", "t-14-b", "t-12-cart")
        git(self.lane, "checkout", "-q", "--detach")
        git(self.repo, "branch", "-D", "t-12-cart")
        self.assertIsNone(self.guard("git branch -D t-14-a"))  # t-14-b still holds it
        for cmd in ("git branch -D t-14-a t-14-b", "git branch -D t-14-a; git branch -D t-14-b"):
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.guard(cmd), cmd)

    def test_a_failed_tip_lookup_is_not_permission(self):  # P-05
        with mock.patch.object(_prstate, "_git", return_value=(128, "")):
            ok, _why = _prstate.tip_covered(str(self.repo), "t-12-cart", {"number": 7, "headRefOid": "a" * 40})
        self.assertFalse(ok)

    def test_a_full_page_of_prs_is_not_proof(self):  # P-07
        many = [("MERGED", n) for n in range(1, getattr(_prstate, "PR_LIMIT", 20) + 1)]
        self.set_prs({"t-12-cart": many})
        self.assertIsNotNone(self.guard("git branch -D t-12-cart"))

    def test_empty_or_odd_gh_output_is_not_no_pr(self):  # P-27
        for out in ("", "{}", "null", '[{"state": 5}]', '["x"]'):
            done = subprocess.CompletedProcess(["gh"], 0, stdout=out, stderr="")
            with self.subTest(out=out), mock.patch.object(_prstate.shutil, "which", return_value="gh"), \
                    mock.patch.object(_prstate.subprocess, "run", return_value=done):
                with self.assertRaises(_prstate.GhUnavailable):
                    _prstate.pull_requests("t-12-cart", str(self.repo))

    def test_slow_checks_stop_inside_the_budget(self):  # G-13, P-06
        real_run = subprocess.run

        def slow_gh(args, **kw):
            if "pr" not in args:
                return real_run(args, **kw)
            wait = kw.get("timeout") or 30
            time.sleep(min(wait, 30))
            raise subprocess.TimeoutExpired(args, wait)
        started = time.monotonic()
        with mock.patch.object(_prstate.subprocess, "run", side_effect=slow_gh), \
                mock.patch.object(_prstate.shutil, "which", return_value="gh"):
            reason = lane_guard.check("git branch -D t-12-cart", str(self.repo), deadline=4)
        self.assertIsNotNone(reason)
        self.assertLess(time.monotonic() - started, 4.5)

        def slow_allow(*_a):
            time.sleep(0.05)
        with mock.patch.object(lane_guard, "check_one", side_effect=slow_allow):
            self.assertIn("ran out of time", lane_guard.check("git branch -D t-12-cart", str(self.repo),
                                                              deadline=0.01) or "")

    def test_without_gh_it_fails_closed(self):
        with mock.patch.object(_prstate.shutil, "which", return_value=None):
            reason = lane_guard.check("git branch -D t-12-cart", str(self.repo))
        self.assertIn("`gh` is not on PATH", reason)
        self.assertIn("https://cli.github.com", reason)


if __name__ == "__main__":
    unittest.main()
