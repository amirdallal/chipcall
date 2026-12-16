"""scripts/lane.py: `close` removes a lane only after its PR merged; `status` reports every lane."""
import os
import unittest
from unittest import mock

from helpers import SCRIPTS, GitCase, git

import _prstate


class LaneScript(GitCase):
    def branches(self):
        return git(self.repo, "branch", "--format=%(refname:short)").split()

    def test_close_refuses_until_merged_then_removes_lane_and_branch(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        code, out, _ = self.lane_py("close", "--path", self.lane)
        self.assertEqual(code, 1, out)
        self.assertIn("still OPEN", out["reason"])
        self.assertTrue(self.lane.exists())
        self.assertIn("t-12-cart", self.branches())

        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        code, out, err = self.lane_py("close", "--path", self.lane)
        self.assertEqual(code, 0, (out, err))
        self.assertTrue(out["closed"])
        self.assertFalse(self.lane.exists())
        self.assertNotIn("t-12-cart", self.branches())

    def test_close_refuses_changed_files_and_unmerged_commits(self):
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        (self.lane / "notes.txt").write_text("draft\n", encoding="utf-8")
        code, out, _ = self.lane_py("close", "--path", self.lane)
        self.assertEqual(code, 1)
        self.assertIn("changed or untracked file(s)", out["reason"])
        git(self.lane, "add", "notes.txt")
        git(self.lane, "commit", "-q", "-m", "late work")
        code, out, _ = self.lane_py("close", "--path", self.lane)
        self.assertEqual(code, 1)
        self.assertIn("commits that PR #7 did not merge", out["reason"])
        self.assertTrue(self.lane.exists())

    def test_close_refuses_the_primary_checkout_and_its_own_cwd(self):
        self.set_prs({"main": [("MERGED", 1)], "t-12-cart": [("MERGED", 7)]})
        code, out, _ = self.lane_py("close", "--path", self.repo)
        self.assertEqual(code, 1)
        self.assertIn("primary checkout", out["reason"])
        code, out, _ = self.lane_py("close", "--path", self.lane, cwd=self.lane)
        self.assertEqual(code, 1)
        self.assertIn("shell is inside", out["reason"])

    def test_dry_run_changes_nothing(self):
        origin = self.tmp / "origin.git"  # a real origin: without one, close cannot check the remote branch
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo, "remote", "add", "origin", str(origin))
        git(self.repo, "push", "-q", "origin", "t-12-cart")
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        code, out, _ = self.lane_py("close", "--path", self.lane, "--dry-run", "--delete-remote")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["dry_run"])
        self.assertTrue(any(a.endswith("origin --delete t-12-cart") for a in out["actions"]), out["actions"])
        self.assertTrue(self.lane.exists())
        self.assertEqual(git(origin, "branch", "--list", "t-12-cart").strip("* "), "t-12-cart")

    def test_status_lists_lanes_with_their_verdict(self):
        self.set_prs({"t-12-cart": [("OPEN", 7)]})
        code, out, _ = self.lane_py("status", "--repo", self.repo)
        self.assertEqual(code, 0, out)
        [lane] = out["lanes"]
        self.assertEqual((lane["branch"], lane["pr"]["state"]), ("t-12-cart", "OPEN"))
        self.assertTrue(lane["close"].startswith("refuses: PR #7"))

    def test_a_half_finished_close_can_be_run_again(self):
        import shutil
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        shutil.rmtree(self.lane)  # the folder went, git still lists the lane and the branch is still there
        code, out, _ = self.lane_py("close", "--path", self.lane)
        self.assertEqual(code, 2)
        self.assertIn("add --repo", out["error"])
        code, out, err = self.lane_py("close", "--path", self.lane, "--repo", self.repo)
        self.assertEqual(code, 0, (out, err))
        self.assertNotIn("t-12-cart", self.branches())

    def test_delete_remote_when_github_already_deleted_it(self):
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo, "remote", "add", "origin", str(origin))
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        code, out, err = self.lane_py("close", "--path", self.lane, "--delete-remote")
        self.assertEqual(code, 0, (out, err))
        self.assertTrue(out["closed"])
        self.assertIn("origin has no branch t-12-cart", out["note"])

    def test_without_gh_it_says_how_to_install(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("lane_script", os.path.join(SCRIPTS, "lane.py"))
        lane = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lane)
        with mock.patch.object(_prstate.shutil, "which", return_value=None), \
                mock.patch("builtins.print") as printed:
            code = lane.main(["status", "--repo", str(self.repo)])
        self.assertEqual(code, 2)
        self.assertIn("https://cli.github.com", printed.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
