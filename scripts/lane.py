#!/usr/bin/env python3
"""Close a chip's lane (its git worktree and branch) only after its pull request merged.

  python3 scripts/lane.py close  --path <worktree> [--repo <checkout>] [--branch <name>] [--delete-remote] [--dry-run]
  python3 scripts/lane.py status --repo <checkout>
  (on Windows, `python` or `py -3` in place of `python3`)

`close` refuses unless GitHub (through `gh`) says a PR from the lane's branch MERGED and none is still
OPEN, the local branch tip is inside the merged PR, the worktree has no changed or untracked files, it is
not the primary checkout, it is not locked, and your shell is not standing inside it. With
--delete-remote it also refuses unless origin's copy of the branch is inside the merged PR, or origin
has no such branch. Then it deletes, in this order: origin's branch (only if it still points where it
pointed when checked), the worktree, and the local branch (only if it still points at the tip that was
checked). Each step refuses if something moved, and nothing after it runs, so running close again
finishes the job. If the worktree is already gone from git's list, pass --repo and --branch to finish.
`status` lists every lane of a checkout with its PR state and what `close` would do. Both print one
JSON object. Exit 0 = done (or nothing refused), 1 = refused, 2 = usage or a missing tool.

Worktree creation is not here: start lanes with your agent's own worktree support or `git worktree add`.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
from _prstate import GH_MISSING, GhUnavailable, commit_covered, gh_path, local_tip, pull_requests, verdict  # noqa: E402


def run_git(cwd, *args):
    run = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                         env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return run.returncode, run.stdout.strip(), (run.stderr or run.stdout).strip()


def git(cwd, *args, check=True):
    code, out, err = run_git(cwd, *args)
    if check and code != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), err))
    return out if code == 0 else None


def same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def inside(child, parent):
    child = os.path.normcase(os.path.realpath(child))
    parent = os.path.normcase(os.path.realpath(parent))
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def worktrees(repo):
    items, cur = [], None
    for line in (git(repo, "worktree", "list", "--porcelain", check=False) or "").splitlines():
        if line.startswith("worktree "):
            cur = {"path": line[9:], "branch": None, "locked": False, "bare": False}
            items.append(cur)
        elif cur and line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "", 1)
        elif cur and line.startswith("locked"):
            cur["locked"] = True
        elif cur and line == "bare":
            cur["bare"] = True
    return items


def primary(repo):
    """The primary checkout of the repository `repo` belongs to: git lists it first, from any worktree."""
    items = worktrees(repo) if os.path.isdir(repo) else []
    return items[0]["path"] if items else None


def lane_info(repo, wt):
    missing = not os.path.isdir(wt["path"])
    changed = "" if missing else git(wt["path"], "status", "--porcelain", check=False)
    info = {"path": wt["path"], "branch": wt["branch"], "locked": wt["locked"], "missing": missing,
            "changes": None if changed is None else len(changed.splitlines()), "pr": None, "tip": None}
    if wt["branch"]:
        tip = local_tip(repo, wt["branch"])  # the verdict below is about this commit and no other
        ok, pr, why = verdict(pull_requests(wt["branch"], repo))
        if ok and tip:
            ok, why = commit_covered(repo, tip, pr)
        elif ok:
            ok, why = False, "there is no local branch %s" % wt["branch"]
        info.update(tip=tip, merged=ok, why=why,
                    pr=pr and {k: pr.get(k) for k in ("number", "state", "headRefOid")})
    else:
        info.update(merged=False, why="detached: no branch, so no pull request")
    return info


def refusal(repo, info):
    """Why `close` must not touch this lane, or None."""
    if same(repo, info["path"]):
        return "that is the primary checkout, not a lane"
    if inside(os.getcwd(), info["path"]):
        return "your shell is inside this worktree; run close from somewhere else"
    if not info["merged"]:
        return "%s; nothing is deleted before GitHub says MERGED" % info["why"]
    if info["changes"]:
        return "%d changed or untracked file(s) in the worktree; commit or discard them first" % info["changes"]
    if info["changes"] is None:
        return "git could not read the worktree's status"
    if info["locked"]:
        return "the worktree is locked (`git worktree unlock` it if that lock is stale)"
    return None


def remote_check(repo, branch, pr):
    """(reason, oid): why origin's branch must not be deleted, or the commit it points at (None if absent)."""
    code, out, err = run_git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/" + branch)
    if code == 2:
        return None, None
    if code != 0 or not out:
        return "could not ask origin about branch %s (%s); nothing was deleted" % (branch, err[:200]), None
    oid = out.split()[0]
    ok, why = commit_covered(repo, oid, pr)
    if not ok:
        return "origin's %s is at %s: %s; nothing was deleted" % (branch, oid[:10], why), None
    return None, oid


def find_lane(repo, path, branch):
    """(code, error, wt) for the lane at `path`; with `branch`, a lane whose worktree git no longer lists."""
    listed = worktrees(repo)
    wt = next((w for w in listed if same(w["path"], path)), None)
    if wt and branch and wt["branch"] != branch:
        return 2, "%s is on branch %s, not %s" % (path, wt["branch"], branch), None
    if wt:
        return 0, None, wt
    if not branch:
        return 2, ("%s is not in %s's worktree list. If an earlier close removed it and stopped before "
                   "deleting the branch, run again with --branch <name>" % (path, repo)), None
    if any(w["branch"] == branch for w in listed):
        return 1, "branch %s is checked out in another worktree" % branch, None
    return 0, None, {"path": path, "branch": branch, "locked": False, "bare": False, "gone": True}


def close(path, delete_remote, dry_run, repo=None, branch=None):
    found = primary(path) if os.path.isdir(path) else None
    if not found and repo:
        found = primary(repo)
    if not found:
        return 2, {"ok": False, "error": "not a git worktree: %s (if its folder is gone, add --repo <checkout>)"
                   % (repo or path)}
    repo = found
    code, error, wt = find_lane(repo, path, branch)
    if code:
        return code, {"ok": False, "closed": False, ("error" if code == 2 else "reason"): error}
    info = lane_info(repo, wt)
    reason = refusal(repo, info)
    remote_oid = None
    if not reason and delete_remote:
        reason, remote_oid = remote_check(repo, wt["branch"], info["pr"])
    if reason:
        return 1, {"ok": False, "closed": False, "reason": reason, **info}
    name, tip = wt["branch"], info["tip"]
    actions = ([] if wt.get("gone") else ["git worktree remove %s" % wt["path"]]) + \
        ["git update-ref -d refs/heads/%s %s" % (name, tip)]
    if remote_oid:
        actions.insert(0, "git push --force-with-lease=refs/heads/%s:%s origin --delete %s" % (name, remote_oid, name))
    if dry_run:
        return 0, {"ok": True, "closed": False, "dry_run": True, "actions": actions, **info}

    def stop(why):
        return 1, {"ok": False, "closed": False, "reason": why, "done": done, **info}
    done = []
    if local_tip(repo, name) != tip:
        return stop("branch %s moved after it was checked; nothing was deleted" % name)
    if remote_oid:
        code, _, err = run_git(repo, "push", "--force-with-lease=refs/heads/%s:%s" % (name, remote_oid),
                               "origin", "--delete", name)
        if code:
            return stop("deleting origin's %s failed (%s); nothing local was deleted, run close again"
                        % (name, err[:200]))
        done.append("deleted origin's %s" % name)
    if not wt.get("gone"):
        git(repo, "worktree", "remove", wt["path"], check=False)  # refuses by itself if files changed
        if any(same(w["path"], wt["path"]) for w in worktrees(repo)):
            return stop("git still lists the worktree; the branch was kept")
        done.append("removed the worktree")
    code, _, err = run_git(repo, "update-ref", "-d", "refs/heads/" + name, tip)
    if code:
        return stop("branch %s moved during the close, so it was kept (%s)" % (name, err[:200]))
    done.append("deleted branch %s" % name)
    result = {"ok": True, "closed": True, "actions": actions, "done": done, **info}
    if delete_remote and not remote_oid:
        result["note"] = "origin has no branch %s (already deleted, e.g. by GitHub after the merge)" % name
    return 0, result


def status(repo):
    top = primary(repo)
    if not top:
        return 2, {"ok": False, "error": "not a git checkout: %s" % repo}
    lanes = []
    for wt in worktrees(top):
        if wt["bare"] or same(wt["path"], top):
            continue
        info = lane_info(top, wt)
        reason = refusal(top, info)
        info["close"] = "would close" if reason is None else "refuses: " + reason
        lanes.append(info)
    return 0, {"ok": True, "repo": top, "lanes": lanes}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lane.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("close", help="remove a merged lane's worktree and branch")
    c.add_argument("--path", required=True)
    c.add_argument("--repo", help="the primary checkout; needed only when the lane's folder is already gone")
    c.add_argument("--branch", help="the lane's branch; needed only when git no longer lists the worktree")
    c.add_argument("--delete-remote", action="store_true")
    c.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("status", help="list a checkout's lanes and their PR state")
    s.add_argument("--repo", required=True)
    args = ap.parse_args(argv)
    if not gh_path():
        code, out = 2, {"ok": False, "error": GH_MISSING}
    else:
        try:
            code, out = close(args.path, args.delete_remote, args.dry_run, args.repo, args.branch) \
                if args.cmd == "close" else status(args.repo)
        except GhUnavailable as exc:
            code, out = 2, {"ok": False, "error": str(exc)}
        except RuntimeError as exc:
            code, out = 1, {"ok": False, "error": str(exc)}
    print(json.dumps(out, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
