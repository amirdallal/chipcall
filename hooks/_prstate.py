"""Ask GitHub, through the `gh` command, whether a branch's pull request has merged.

Git cannot answer this: a squash merge leaves the branch's commits off main, so "is it an ancestor of
main" says no for work that did land. Only GitHub knows. An OPEN pull request on the branch wins over a
MERGED one: a second PR can reuse the branch of a merged first one, and deleting that branch closes it.
"""
import json
import os
import re
import shutil
import subprocess
import time

GH_MISSING = ("the GitHub CLI `gh` is not on PATH, so nobody can tell whether this branch's pull request "
              "merged. Install it from https://cli.github.com and run `gh auth login`.")
PR_LIMIT = 100  # a full page may hide an older OPEN pull request, so a full page is refused
STATES = ("OPEN", "MERGED", "CLOSED")
_stop = None  # monotonic time by which every check must be done; None means no budget


class GhUnavailable(Exception):
    """gh is missing, not signed in, or the lookup failed: the caller must refuse, never guess."""


class OutOfTime(GhUnavailable):
    """The time budget ran out before the check finished."""


def start_budget(seconds):
    """Every later gh or git call waits at most for what is left of `seconds`; None removes the budget."""
    global _stop
    _stop = None if seconds is None else time.monotonic() + seconds


def time_left():
    return None if _stop is None else _stop - time.monotonic()


def _timeout(cap):
    left = time_left()
    if left is None:
        return cap
    if left < 1:
        raise OutOfTime("the guard ran out of time before it could finish checking")
    return min(cap, left - 0.5)


def gh_path():
    return shutil.which("gh")


def _valid(pr):
    return isinstance(pr, dict) and pr.get("state") in STATES and isinstance(pr.get("number"), int)


def pull_requests(branch, cwd):
    """Every PR (any state) whose head is `branch`, as [{"number", "state", "url", "headRefOid"}]."""
    exe = gh_path()
    if not exe:
        raise GhUnavailable(GH_MISSING)
    try:
        run = subprocess.run([exe, "pr", "list", "--head", branch, "--state", "all",
                              "--json", "number,state,url,headRefOid", "--limit", str(PR_LIMIT)],
                             cwd=cwd, capture_output=True, text=True, timeout=_timeout(20),
                             stdin=subprocess.DEVNULL, env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GhUnavailable("`gh pr list` could not run: %s" % exc)
    if run.returncode != 0:
        raise GhUnavailable("`gh pr list` failed: %s" % (run.stderr or run.stdout).strip()[:300])
    try:
        prs = json.loads(run.stdout or "")
    except ValueError:
        raise GhUnavailable("`gh pr list` printed something that is not a JSON list")
    if not isinstance(prs, list) or not all(_valid(p) for p in prs):
        raise GhUnavailable("`gh pr list` did not print a list of pull requests with a number and a state")
    if len(prs) >= PR_LIMIT:
        raise GhUnavailable("branch %s has %d or more pull requests, more than the guard reads, so an "
                            "OPEN one could be missing" % (branch, PR_LIMIT))
    return prs


def verdict(prs):
    """(ok, pr, why). ok only when some PR MERGED and none is OPEN."""
    open_pr = next((p for p in prs if p.get("state") == "OPEN"), None)
    if open_pr:
        return False, open_pr, "PR #%s on this branch is still OPEN" % open_pr.get("number")
    merged = next((p for p in prs if p.get("state") == "MERGED"), None)
    if merged:
        return True, merged, "PR #%s MERGED" % merged.get("number")
    if prs:
        return False, prs[0], "PR #%s is %s, not MERGED" % (prs[0].get("number"), prs[0].get("state"))
    return False, None, "no pull request was ever opened from this branch"


def branch_merged(branch, cwd):
    """(ok, pr, why) for this branch, asking GitHub. Raises GhUnavailable when gh cannot answer."""
    return verdict(pull_requests(branch, cwd))


# https://host/owner/name, ssh://user@host:port/owner/name, user@host:owner/name and host.tld:owner/name
# (git's scp form; a dot in a user-less host keeps `C:/x/y` a Windows path), with or without .git
SLUG_URL = re.compile(r"^(?:(?:https?|ssh|git)://(?:[^@/\s]+@)?([^/@:\s]+)(?::\d+)?/|[^@/:\s]+@([^/:\s]+):/?"
                      r"|([^@/:\s]+\.[^@/:\s]+):/?)([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", re.I)
SAME_HOST = {"ssh.github.com": "github.com"}  # GitHub's ssh-over-443 host


def repo_slug(url):
    """"host/owner/name" in lower case from an https or ssh URL; None for anything else (a local path, a
    file:// URL, a URL with more or fewer than two path parts)."""
    m = SLUG_URL.match((url or "").strip())
    if not m:
        return None
    host = (m.group(1) or m.group(2) or m.group(3)).lower()
    return "%s/%s/%s" % (SAME_HOST.get(host, host), m.group(4).lower(), m.group(5).lower())


def gh_repo(cwd):
    """The repository `gh` resolves in this checkout (the one `gh pr list` asks), as lower-case
    "host/owner/name". Raises GhUnavailable when gh cannot say."""
    exe = gh_path()
    if not exe:
        raise GhUnavailable(GH_MISSING)
    try:
        run = subprocess.run([exe, "repo", "view", "--json", "url"], cwd=cwd, capture_output=True,
                             text=True, timeout=_timeout(20), stdin=subprocess.DEVNULL,
                             env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GhUnavailable("`gh repo view` could not run: %s" % exc)
    try:
        url = json.loads(run.stdout or "").get("url") if run.returncode == 0 else None
    except (ValueError, AttributeError):
        url = None
    slug = repo_slug(url) if isinstance(url, str) else None
    if not slug:
        raise GhUnavailable("`gh repo view` did not say which repository this checkout is")
    return slug


def _git(repo, *args, quiet=False):
    """(exit code, stripped stdout); 128 when git could not run or ran past its time. `quiet` sends the
    output nowhere, so a helper process git leaves behind (a fetch's transport) cannot hold the pipe open."""
    out = subprocess.DEVNULL if quiet else subprocess.PIPE
    try:  # stderr goes nowhere: a transport helper (ls-remote, fetch) inherits it and could hold it open
        run = subprocess.run(["git", "-C", repo, *args], stdout=out, stderr=subprocess.DEVNULL, text=True,
                             stdin=subprocess.DEVNULL, timeout=_timeout(20),
                             env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.TimeoutExpired):
        return 128, ""
    return run.returncode, (run.stdout or "").strip()


def local_tip(repo, branch):
    """The branch's commit, "" when there is no such branch, None when git could not answer."""
    code, out = _git(repo, "rev-parse", "--verify", "--quiet", "refs/heads/%s^{commit}" % branch)
    if code == 0 and out:
        return out
    return "" if code == 1 else None


def unique_commits(repo, branch, also=()):
    """Commits on the local branch that no other branch or remote-tracking ref has: what deleting it loses.
    `also` names branches deleted by the same command, which cannot count as a backup either."""
    excludes = ["--exclude=%s" % b for b in (branch, *also)]  # --exclude is relative to refs/heads
    code, out = _git(repo, "rev-list", "--count", "refs/heads/%s" % branch, "--not", *excludes,
                     "--branches", "--remotes")
    return int(out) if code == 0 and out.isdigit() else None


def tip_covered(repo, branch, pr):
    """(ok, why): the local branch holds nothing the merged PR did not. A branch name reused after the
    merge, or commits made after it and never pushed, would otherwise be deleted along with the lane."""
    tip = local_tip(repo, branch)
    if tip is None:
        return False, "git could not read the tip of %s" % branch
    if not tip:
        return True, "no local branch"
    return commit_covered(repo, tip, pr)


def commit_covered(repo, tip, pr):
    """(ok, why): commit `tip` is the PR's head or an ancestor of it. Fetches the head once if it is
    missing locally (the PR was updated on GitHub before it merged)."""
    head = (pr or {}).get("headRefOid")
    number = (pr or {}).get("number")
    if head and tip == head:
        return True, "the tip is the merged PR's head"
    if not head:
        return False, "GitHub did not say which commit PR #%s merged" % number
    code, _ = _git(repo, "merge-base", "--is-ancestor", tip, head)
    if code not in (0, 1):
        _git(repo, "fetch", "--quiet", "origin", head, quiet=True)
        code, _ = _git(repo, "merge-base", "--is-ancestor", tip, head)
    if code == 0:
        return True, "the tip is inside the merged PR"
    if code == 1:
        return False, ("the branch has commits that PR #%s did not merge (tip %s, PR head %s)"
                       % (number, tip[:10], head[:10]))
    return False, "cannot verify the branch against PR #%s: its head %s is not available here" % (number, head[:10])
