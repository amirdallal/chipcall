#!/usr/bin/env python3
"""PreToolUse hook for Bash and PowerShell: refuse to delete a worktree or a branch whose pull request has
not merged.

Watched: `git worktree remove`, `git branch -d/-D/--delete`, `git push --delete|-d`, `git push <remote>
:<branch>` (also `+:<branch>`), `git push --prune|--mirror` and `gh pr close --delete-branch`. A local
branch (or a worktree's branch) may go when GitHub says a PR from it MERGED, none is OPEN and the local tip
is inside the merged PR, or when it never had a PR and holds no commit that another branch or remote
lacks. A remote branch may go only after a MERGED PR with none OPEN, and only if the remote tip is inside
it. A worktree with changed or untracked files is never removed. Anything the hook cannot verify is
refused, and the reason points at `lane.py close`. This guards against accidents; it is not a security
boundary. Reading the command is in _lane_targets.py; this file asks GitHub and git about each target.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from _hookio import deny, read_payload  # noqa: E402
from _lane_targets import UNSURE, local_path, ref_name, targets  # noqa: E402
from _prstate import (GhUnavailable, OutOfTime, _git, branch_merged, commit_covered, gh_repo,  # noqa: E402
                      repo_slug, start_budget, time_left, tip_covered, unique_commits)


def python_command(executable=sys.executable, which=shutil.which):
    """A command that starts Python 3 in the agent's shell: the running interpreter's own name when PATH
    finds a real one by it (`python3` on Debian, Ubuntu and macOS, `python` on Windows), else `py -3`, else
    the interpreter's full path. A bare `python` is missing on Debian and Ubuntu, and on Windows a name PATH
    resolves to the Store stub runs nothing. `py -3` comes before a full path because a quoted path does
    not run as a command in PowerShell."""
    def real(cmd):
        found = which(cmd)
        return bool(found) and "WindowsApps" not in found

    path = (executable or "").replace("\\", "/")  # split the same way on every OS
    name = path.rsplit("/", 1)[-1]
    if name.lower().endswith(".exe"):
        name = name[:-4]
    for cmd in ([name] if name else ["python3", "python"]):
        if real(cmd):
            return cmd
    if real("py"):
        return "py -3"
    if not path:
        return "python3"
    return '"%s"' % path if " " in path else path


def lane_command(python, script):
    """The close command the refusals name. The script path is always in double quotes, which bash, zsh and
    PowerShell all take as one argument, so a kit folder with a space in it still works."""
    return '%s "%s" close --path <worktree>' % (python, script.replace("\\", "/"))


LANE = lane_command(python_command(), os.path.join(os.path.dirname(HERE), "scripts", "lane.py"))
DEADLINE = 45  # seconds; the wiring gives the hook 60, and a hook killed by its timeout lets the command run
OUT_OF_TIME = "Lane guard ran out of time checking this command; nothing was deleted. Use `%s`." % LANE


def worktree_entry(repo, path):
    """{"path", "branch"} for the worktree at `path` (branch None when detached), or None if unknown."""
    _code, out = _git(repo, "worktree", "list", "--porcelain")
    want = os.path.normcase(os.path.realpath(local_path(repo, path)))
    entry = None
    for line in out.splitlines() + [""]:
        if line.startswith("worktree "):
            entry = {"path": line[9:], "branch": None}
        elif line.startswith("branch ") and entry:
            entry["branch"] = ref_name(line[7:])
        elif not line and entry:
            if os.path.normcase(os.path.realpath(entry["path"])) == want:
                return entry
            entry = None
    return None


def remote_urls(repo, remote, push):
    """Every URL git uses for `remote` (insteadOf rules applied), or [] when git cannot say."""
    code, out = _git(repo, "remote", "get-url", *(["--push"] if push else []), "--all", remote)
    return out.splitlines() if code == 0 else []


def remote_branch_exists(repo, remote, name):
    """True or False: some push URL of the remote has refs/heads/<name>, asked over the network (a local tag
    of the same name proves nothing about the remote's branches). None when any of them cannot be asked."""
    urls, found = remote_urls(repo, remote, push=True), False
    for url in urls:  # the push URLs: that is where the delete goes, whatever the fetch URL says
        code, out = _git(repo, "ls-remote", url, "refs/heads/" + name)
        if code != 0:
            return None
        found = found or any(line.split()[-1:] == ["refs/heads/" + name] for line in out.splitlines())
    return found if urls else None


def other_repo(repo, remote):
    """None when every URL of `remote`, fetch and push, names the repository `gh` resolves (where the PR
    was checked), so the tip read below and the delete both reach it; otherwise why not. A failed lookup
    counts as not."""
    try:
        want = gh_repo(repo)
    except GhUnavailable as exc:
        return str(exc).rstrip(".")
    urls = remote_urls(repo, remote, push=False) + remote_urls(repo, remote, push=True)
    if not urls:
        return "git cannot say where `%s` points; only a named remote can be checked" % remote
    for url in urls:  # the URL itself is never printed: it can carry a token
        slug = repo_slug(url)
        if slug != want:
            return ("remote `%s` points at %s, not at %s, the repository `gh` checked the pull request in"
                    % (remote, slug or "a URL that is not a host/owner/name", want))
    return None


def merged_or_reason(kind, repo, branch, what, others=()):
    try:
        ok, pr, why = branch_merged(branch, repo)
    except GhUnavailable as exc:
        return "Lane guard refused to %s: %s Nothing was deleted." % (what, exc)
    if ok and kind == "local":
        ok, why = tip_covered(repo, branch, pr)
    elif ok:
        elsewhere = other_repo(repo, kind.split(":", 1)[1])
        if elsewhere:
            return ("Lane guard refused to %s: %s. The guard lets a remote branch go only on the repository "
                    "`gh` resolves, where its pull request was checked. Use `%s --delete-remote`. Nothing was "
                    "deleted." % (what, elsewhere, LANE))
        code, out = _git(repo, "ls-remote", kind.split(":", 1)[1], "refs/heads/" + branch)
        if code != 0:
            return "Lane guard refused to %s: could not read the remote branch's tip. Nothing was deleted." % what
        if out.split():
            ok, why = commit_covered(repo, out.split()[0], pr)
    elif pr is None and kind == "local" and unique_commits(repo, branch, others) == 0:
        return None  # never had a PR, and every commit on it stays on a branch this command keeps
    if ok:
        return None
    return ("Lane guard refused to %s: %s. A branch is deleted only after its pull request MERGED; deleting "
            "the branch of an open PR closes that PR. Once it has merged, close the lane with `%s`, which "
            "checks again and removes the worktree and branch together." % (what, why, LANE))


def check_one(kind, repo, name, what, others=()):
    if kind == "refuse":
        return "Lane guard refused this command: %s. Close one lane at a time with `%s`." % (what, LANE)
    if UNSURE.search(name):
        return ("Lane guard refused to %s: `%s` is not a literal name, so it cannot be checked. Name each branch "
                "or use `%s`." % (what, name, LANE))
    if kind == "worktree":
        entry = worktree_entry(repo, name)
        if entry is None:
            return "Lane guard refused to %s: git does not list a worktree at that path. Use `%s`." % (what, LANE)
        code, out = _git(entry["path"], "status", "--porcelain")
        if code != 0:
            return "Lane guard refused to %s: git could not read its status, so unsaved files could be lost." % what
        if out:
            return ("Lane guard refused to %s: %d changed or untracked file(s) in it would be lost; commit or "
                    "discard them first." % (what, len(out.splitlines())))
        if entry["branch"] is None:
            code, out = _git(entry["path"], "branch", "-a", "--contains", "HEAD")
            if code == 0 and out.strip():
                return None
            return "Lane guard refused to %s: its detached HEAD is on no branch, so its commits would be lost." % what
        kind, name = "local", entry["branch"]
    if kind.startswith("remote:") and _git(repo, "rev-parse", "--verify", "--quiet", "refs/tags/" + name)[0] == 0:
        exists = remote_branch_exists(repo, kind.split(":", 1)[1], name)
        if exists is None:
            return ("Lane guard refused to %s: `%s` is a local tag, and the remote could not be asked whether it "
                    "also has a branch of that name. Use `%s`." % (what, name, LANE))
        if not exists:
            return None  # only a tag of that name: deleting it touches no lane
    return merged_or_reason(kind, repo, name, what, others)


def check(command, cwd, deadline=DEADLINE, powershell=False):
    """None to allow, or the reason to refuse. Every gh and git call shares one time budget."""
    start_budget(deadline)
    try:
        found = targets(command, cwd, powershell)
        doomed = {}  # repo -> local branches this command deletes
        for kind, repo, name, _what in found:
            if kind == "local":
                doomed.setdefault(os.path.normcase(os.path.abspath(repo)), set()).add(name)
        for kind, repo, name, what in found:
            if time_left() <= 0:
                return OUT_OF_TIME
            others = sorted(doomed.get(os.path.normcase(os.path.abspath(repo)), set()) - {name})
            reason = check_one(kind, repo, name, what, tuple(others))
            if reason:
                return reason
        return OUT_OF_TIME if time_left() <= 0 else None  # a check that ended late proves nothing
    except OutOfTime:
        return OUT_OF_TIME
    finally:
        start_budget(None)


def main():
    data = read_payload()
    command = (data.get("tool_input") or {}).get("command") or ""
    try:
        reason = check(command, data.get("cwd") or os.getcwd(), powershell=data.get("tool_name") == "PowerShell")
    except Exception as exc:  # a guard that crashes must not wave the deletion through
        reason = "Lane guard could not check this command (%s); nothing was deleted." % exc
    if reason:
        deny(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
