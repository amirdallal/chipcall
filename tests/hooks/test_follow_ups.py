"""Follow-ups to the repairs: the queue keeps a running job's slot when the same agent makes another call
(P-14), a remote branch is deleted only on the repository `gh` resolves (P-07), and a name that is a local
tag is checked against the remote's branches before it counts as a tag."""
import unittest

from helpers import GitCase, QueueCase, git

import _prstate

ACME = "github.com/acme/acme-shop"


class NoEarlyFree(QueueCase):
    def test_a_second_call_from_the_same_agent_does_not_evict_a_running_job(self):
        self.assertIsNone(self.acquire("A", "a1"))  # a heavy foreground job holds the only slot
        self.assertIsNone(self.acquire("A", "a2", command="git status"))  # a light call from the same agent
        self.assertEqual(self.holders(), ["A/"])
        self.assertIn("a1", self.state()["slots"])
        self.assertIn("in line", self.acquire("A", "a3") or "")  # a heavy one waits like anyone else
        self.assertIn("a1", self.state()["slots"])


class RemoteIdentity(GitCase):
    def setUp(self):
        super().setUp()
        self.set_prs({"t-12-cart": [("MERGED", 7)]})
        self.env["FAKE_GH_REPO"] = "Acme/Acme-Shop"  # gh's answer; the match ignores case
        self.github_remote("origin", "acme")
        self.github_remote("fork", "someone")

    def test_a_merged_branch_goes_only_from_the_repo_gh_resolves(self):
        self.assertIsNone(self.guard("git push origin --delete t-12-cart"))
        for cmd in ("git push fork --delete t-12-cart", "git push fork :t-12-cart", "git push -d fork t-12-cart"):
            with self.subTest(cmd=cmd):
                reason = self.guard(cmd) or ""
                self.assertIn("someone/acme-shop", reason)
                self.assertIn("scripts/lane.py", reason)

    def test_fetch_and_push_must_both_be_that_repo(self):
        git(self.repo, "remote", "set-url", "--push", "origin", "git@github.com:someone/acme-shop.git")
        self.assertIn("someone/acme-shop", self.guard("git push origin --delete t-12-cart") or "")
        # the reverse: the tip would be read from the fork while the delete goes to acme
        git(self.repo, "remote", "set-url", "origin", "git@github.com:someone/acme-shop.git")
        git(self.repo, "remote", "set-url", "--push", "origin", "git@github.com:acme/acme-shop.git")
        self.assertIn("someone/acme-shop", self.guard("git push origin --delete t-12-cart") or "")

    def test_a_failed_lookup_refuses(self):
        del self.env["FAKE_GH_REPO"]
        self.assertIn("scripts/lane.py", self.guard("git push origin --delete t-12-cart") or "")
        self.env["FAKE_GH_REPO"] = "acme/acme-shop"
        git(self.repo, "remote", "set-url", "--push", "origin", str(self.tmp / "ssh" / "acme" / "acme-shop.git"))
        self.assertIn("scripts/lane.py", self.guard("git push origin --delete t-12-cart") or "")  # a local path
        self.assertIn("scripts/lane.py", self.guard("git push nowhere --delete t-12-cart") or "")

    def test_url_forms(self):
        for url in ("https://github.com/acme/acme-shop.git", "https://github.com/acme/acme-shop",
                    "https://github.com/acme/acme-shop/", "http://github.com/acme/acme-shop.git",
                    "git@github.com:acme/acme-shop.git", "github.com:acme/acme-shop.git",
                    "ssh://git@github.com/acme/acme-shop.git", "ssh://git@ssh.github.com:443/Acme/acme-shop"):
            with self.subTest(url=url):
                self.assertEqual(_prstate.repo_slug(url), ACME)
        self.assertEqual(_prstate.repo_slug("git@gitlab.com:acme/acme-shop.git"), "gitlab.com/acme/acme-shop")
        for url in ("/srv/git/acme/acme-shop.git", "C:/acme/acme-shop.git", "file:///srv/acme/acme-shop.git",
                    "https://github.com/acme", "acme/acme-shop", ""):
            with self.subTest(url=url):
                self.assertIsNone(_prstate.repo_slug(url))

    def test_the_same_name_on_another_host_is_another_repo(self):
        git(self.repo, "remote", "set-url", "--push", "origin", "git@gitlab.com:acme/acme-shop.git")
        self.assertIn("gitlab.com/acme/acme-shop", self.guard("git push origin --delete t-12-cart") or "")


class TagShortcut(GitCase):
    def setUp(self):
        super().setUp()
        self.origin = self.github_remote("origin", "acme", branch="main")
        git(self.repo, "tag", "v1")

    def test_a_remote_branch_named_like_a_local_tag_is_still_a_branch(self):
        self.assertIsNone(self.guard("git push origin :v1"))  # the remote has no branch v1: a tag delete
        git(self.origin, "branch", "v1", "main")  # someone else's branch v1, never fetched here
        for cmd in ("git push origin :v1", "git push --delete origin v1"):
            with self.subTest(cmd=cmd):
                self.assertIn("no pull request", self.guard(cmd) or "")

    def test_the_push_url_is_asked_not_the_fetch_url(self):
        other = self.github_remote("fork", "someone", branch="main")
        git(other, "branch", "v1", "main")  # only the push URL's repo has a branch v1
        git(self.repo, "remote", "set-url", "--push", "origin", "git@github.com:someone/acme-shop.git")
        self.assertIn("no pull request", self.guard("git push origin :v1") or "")

    def test_an_unreachable_remote_refuses(self):
        self.assertIsNotNone(self.guard("git push nowhere :v1"))


if __name__ == "__main__":
    unittest.main()
