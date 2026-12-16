"""scripts/lane.py close never loses work: not on origin, not in a commit made during the close, not in
another lane, and a close that stopped half way can always be finished."""
import importlib.util
import io
import json
import os
import shutil
import unittest
from contextlib import redirect_stdout
from unittest import mock

from helpers import SCRIPTS, GitCase, git


def load_lane():
    spec = importlib.util.spec_from_file_location("lane_script", os.path.join(SCRIPTS, "lane.py"))
    lane = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lane)
    return lane


class LaneCloseSafety(GitCase):
    def branches(self):
        return git(self.repo, "branch", "--format=%(refname:short)").split()

    def add_origin(self):
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo, "remote", "add", "origin", str(origin))
        git(self.repo, "push", "-q", "origin", "t-12-cart")
        return origin

    def run_in_process(self, lane, *args):
        out = io.StringIO()
        with mock.patch.dict(os.environ, self.env), redirect_stdout(out):
            code = lane.main([str(a) for a in args])
        return code, json.loads(out.getvalue())

    def test_delete_remote_refuses_work_pushed_after_the_merge(self):
        origin = self.add_origin()
        self.set_prs({"t-12-cart": [("MERGED", 7)]})  # merged at the lane's tip A
        later = git(self.repo, "commit-tree", "t-12-cart^{tree}", "-p", "t-12-cart", "-m", "pushed after merge")
        git(self.repo, "push", "-q", "origin", "%s:refs/heads/t-12-cart" % later)  # origin now at B, past A
        code, out, err = self.lane_py("close", "--path", self.lane, "--delete-remote")
        self.assertEqual(code, 1, (out, err))
        self.assertIn("origin", out["reason"])
        self.assertEqual(git(origin, "rev-parse", "refs/heads/t-12-cart"), later)
        self.assertTrue(self.lane.exists())
        self.assertIn("t-12-cart", self.branches())

    def test_remote_lookup_error_is_not_reported_as_deleted(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})  # no origin configured at all
        code, out, err = self.lane_py("close", "--path", self.lane, "--delete-remote")
        self.assertEqual(code, 1, (out, err))
        self.assertNotIn("note", out)
        self.assertTrue(self.lane.exists())
        self.assertIn("t-12-cart", self.branches())

    def test_failed_remote_delete_can_be_retried(self):
        origin = self.add_origin()
        hook = origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho 'deletes refused today' >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        code, out, err = self.lane_py("close", "--path", self.lane, "--delete-remote")
        self.assertEqual(code, 1, (out, err))
        self.assertTrue(self.lane.exists())
        self.assertIn("t-12-cart", self.branches())
        hook.unlink()
        code, out, err = self.lane_py("close", "--path", self.lane, "--delete-remote")
        self.assertEqual(code, 0, (out, err))
        self.assertEqual(git(origin, "branch", "--list", "t-12-cart"), "")
        self.assertNotIn("t-12-cart", self.branches())

    def test_a_commit_made_after_the_verdict_keeps_the_lane(self):
        lane = load_lane()
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        real = lane.lane_info

        def commit_after_verdict(repo, wt):
            info = real(repo, wt)
            git(self.lane, "commit", "-q", "--allow-empty", "-m", "late work")
            return info
        with mock.patch.object(lane, "lane_info", commit_after_verdict):
            code, out = self.run_in_process(lane, "close", "--path", self.lane)
        self.assertEqual(code, 1, out)
        self.assertTrue(self.lane.exists())
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s", "t-12-cart"), "late work")

    def test_a_commit_made_during_removal_keeps_its_branch(self):
        lane = load_lane()
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        real = lane.git

        def commit_then_git(cwd, *args, check=True):
            if args[:2] == ("worktree", "remove"):
                git(self.lane, "commit", "-q", "--allow-empty", "-m", "late work")
            return real(cwd, *args, check=check)
        with mock.patch.object(lane, "git", commit_then_git):
            code, out = self.run_in_process(lane, "close", "--path", self.lane)
        self.assertEqual(code, 1, out)
        self.assertIn("t-12-cart", self.branches())
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s", "t-12-cart"), "late work")

    def test_recovering_one_lane_leaves_other_missing_lanes_listed(self):
        other = self.tmp / "acme-shop-t-13"
        git(self.repo, "worktree", "add", "-q", "-b", "t-13-tax", str(other))
        shutil.rmtree(self.lane)
        shutil.rmtree(other)
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        code, out, err = self.lane_py("close", "--path", self.lane, "--repo", self.repo)
        self.assertEqual(code, 0, (out, err))
        listed = git(self.repo, "worktree", "list", "--porcelain")
        self.assertIn("acme-shop-t-13", listed)
        self.assertIn("t-13-tax", self.branches())

    def test_a_close_stopped_after_the_worktree_went_can_be_finished(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        git(self.repo, "worktree", "remove", str(self.lane))  # the close stopped before the branch went
        code, out, _ = self.lane_py("close", "--path", self.lane, "--repo", self.repo)
        self.assertEqual(code, 2)
        self.assertIn("--branch", out["error"])
        code, out, err = self.lane_py("close", "--path", self.lane, "--repo", self.repo, "--branch", "t-12-cart")
        self.assertEqual(code, 0, (out, err))
        self.assertNotIn("t-12-cart", self.branches())

    def test_finishing_by_branch_still_refuses_unmerged_work(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        git(self.repo, "worktree", "remove", str(self.lane))
        code, out, _ = self.lane_py("close", "--path", self.lane, "--repo", self.repo, "--branch", "t-12-cart")
        self.assertEqual(code, 1, out)
        self.assertIn("t-12-cart", self.branches())

    def test_status_from_a_lane_reports_the_lane_not_the_primary(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)], "main": [("MERGED", 1)]})
        code, out, _ = self.lane_py("status", "--repo", self.lane)
        self.assertEqual(code, 0, out)
        self.assertEqual([lane["branch"] for lane in out["lanes"]], ["t-12-cart"])
        self.assertEqual(os.path.normcase(os.path.realpath(out["repo"])),
                         os.path.normcase(os.path.realpath(str(self.repo))))


if __name__ == "__main__":
    unittest.main()
