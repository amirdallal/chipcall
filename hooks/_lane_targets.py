"""Read a shell command the way the lane guard needs it: which worktrees and branches it would delete, in
which repository, and which forms it cannot read at all (those come back as "refuse").

targets(command, cwd) returns [(kind, repo, name, what)]; kind is local, remote:<name>, worktree or refuse.
Nothing here asks GitHub; lane_guard.py does that for each target.
"""
import os
import re

from _shell import bare_backslash, parse_scoped, program

VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
PUSH_VALUE_OPTS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
UNSURE = re.compile(r"[$`*?{}\[\]]")
DESTRUCTIVE = re.compile(r"worktree\s+remove|\bbranch\b[^\n;&|]*\s-[A-Za-z]*d|--del|\bpush\b[^\n;&|]*\s\+?:"
                         r"|\bpush\b[^\n;&|]*\s-[A-Za-z]*d|--pru|--mi", re.I)
CDS = {"cd", "chdir", "sl", "set-location"}
MOVERS = {"pushd", "popd", "push-location", "pop-location"}
DATA = {"echo", "printf", "write-output", "write-host", "grep", "egrep", "fgrep", "rg"}
WRAPPED = {"powershell", "pwsh", "cmd"}
ENCODED = re.compile(r"-e(c|n[a-z]*)?", re.I)  # PowerShell's -EncodedCommand and its short forms
SHORT = re.compile(r"-[A-Za-z]+")
REPO_ENV = re.compile(r"\bGIT_(DIR|WORK_TREE|COMMON_DIR)\b", re.I)
AS_TEXT = r"\|\s*(bash|sh|zsh|dash|ksh|fish|pwsh|powershell)\b|\b(bash|sh|zsh|dash|ksh|fish)\s+<<" \
          r"|\b(iex|invoke-expression|start-process)\b"
FED_AS_TEXT = {False: re.compile(AS_TEXT + r"|\$\(|`", re.I), True: re.compile(AS_TEXT + r"|\$\(", re.I)}
ELSEWHERE = ("it cannot tell which repository this changes: `--git-dir`, `--work-tree`, `GIT_DIR`, `pushd`, "
             "or a `cd` inside `( )` or `bash -c` can point git at another one. Run the delete on its own, "
             "from the repository it changes")
BACKSLASH = "a backslash path cannot be read safely, because the shell drops the backslash; use a forward-slash path"


def local_path(cwd, path):
    """Resolve a path the way the shell would: `~`, Git Bash's `/c/...`, relative to cwd."""
    path = os.path.expanduser(path)
    if os.name == "nt" and re.match(r"^/[a-zA-Z]/", path):
        path = path[1] + ":" + path[2:]
    return os.path.join(cwd, path)


def split_git(words, cwd):
    """(repo dir, subcommand, args, moved) for a `git ...` word list. moved: an option points git at a
    repository or work tree the guard does not follow."""
    i, moved = 1, False
    while i < len(words) and words[i].startswith("-"):
        moved = moved or words[i].split("=", 1)[0] in ("--git-dir", "--work-tree")
        if words[i] == "-C" and i + 1 < len(words):
            moved = moved or bool(UNSURE.search(words[i + 1]))
            cwd = local_path(cwd, words[i + 1])
        i += 2 if words[i] in VALUE_OPTS else 1
    return (cwd, words[i], words[i + 1:], moved) if i < len(words) else (cwd, "", [], moved)


def ref_name(ref):
    for prefix in ("refs/heads/", "heads/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return ref


def is_long(flag, name, shortest):
    """`flag` is `name` or an abbreviation git accepts (`--del` for `--delete`)."""
    flag = flag.split("=", 1)[0]
    return len(flag) >= shortest and name.startswith(flag)


def push_targets(repo, args):
    plain, flags, i = [], [], 0
    while i < len(args):
        if args[i] in PUSH_VALUE_OPTS:
            i += 2
            continue
        (flags if args[i].startswith("-") else plain).append(args[i])
        i += 1
    dry = False
    for f in flags:  # the last of --dry-run / --no-dry-run wins
        dry = True if f == "--dry-run" or (SHORT.fullmatch(f) and "n" in f) else False if f == "--no-dry-run" else dry
    if dry:
        return []  # a dry run changes no ref
    if any(is_long(f, "--prune", 5) or is_long(f, "--mirror", 4) for f in flags):
        return [("refuse", repo, "", "`git push --prune/--mirror` deletes remote branches it does not name")]
    remote, refs = (plain[0] if plain else "origin"), plain[1:]
    if any(is_long(f, "--delete", 4) or (SHORT.fullmatch(f) and "d" in f) for f in flags):
        names = refs
        if not names:
            return [("refuse", repo, "", "`git push --delete` without a literal branch name")]
    else:  # `:name` and the forced `+:name` both delete
        names = [r.lstrip("+")[1:] for r in refs if r.lstrip("+").startswith(":") and len(r.lstrip("+")) > 1]
    # A bare name may be a tag; lane_guard asks the remote whether it is also a branch there.
    return [("remote:" + remote, repo, ref_name(n), "delete the remote branch %s" % n) for n in names
            if not n.startswith("refs/tags/")]


def git_targets(words, cwd):
    if program(words[0]) == "gh":
        if words[1:3] == ["pr", "close"] and any(is_long(w, "--delete-branch", 4) or (SHORT.fullmatch(w) and "d" in w)
                                                for w in words[3:]):
            return [("refuse", cwd, "", "`gh pr close --delete-branch` deletes the branch of a PR that did not merge")]
        return []
    repo, sub, args, moved = split_git(words, cwd)
    plain = [a for a in args if not a.startswith("-")]
    flags = [a for a in args if a.startswith("-")]
    found = []
    if sub == "worktree" and plain[:1] == ["remove"]:
        found = [("worktree", repo, p, "remove the worktree %s" % p) for p in plain[1:]] or \
            [("refuse", repo, "", "`git worktree remove` without a literal path")]
    elif sub == "branch" and any(is_long(f, "--delete", 4) or (f[1:2] != "-" and set(f[1:]) & set("dD"))
                                 for f in flags):
        if any(f in ("-r", "--remotes") or (f[1:2] != "-" and "r" in f[1:]) for f in flags):
            return []  # drops a remote-tracking ref only; the branch on the remote stays
        found = [("local", repo, ref_name(b), "delete branch %s" % b) for b in plain] or \
            [("refuse", repo, "", "`git branch -d` without a literal branch name")]
    elif sub == "push":
        found = push_targets(repo, args)
    return [("refuse", repo, "", ELSEWHERE)] if found and moved else found


def targets(command, cwd, powershell=False):
    """[(kind, repo, name, what)]; kind is local, remote:<name>, worktree or refuse."""
    items, complete = parse_scoped(command, powershell=powershell)
    if not complete and DESTRUCTIVE.search(command):
        return [("refuse", cwd, "", "an unclosed quote, or shells nested too deep, stop the guard from reading "
                                    "which branch this deletes")]
    if FED_AS_TEXT[powershell].search(command) and DESTRUCTIVE.search(command):
        return [("refuse", cwd, "", "a delete inside `$( )`, backticks, `iex`, or text fed to a shell is not read; "
                                    "run git directly")]
    found, lost = [], None  # lost: why the working directory is no longer known
    for words, scoped in items:
        prog = program(words[0])
        if prog in CDS:
            arg = words[1] if len(words) > 1 else "~"
            if scoped:
                lost = lost or ELSEWHERE
            elif UNSURE.search(arg) or arg.startswith("-"):
                lost = lost or "a `cd` to a path that is not literal comes before it"
            elif not lost:
                cwd = local_path(cwd, arg)
            continue
        if prog in MOVERS:
            lost = lost or ELSEWHERE
            continue
        if prog in WRAPPED:
            if prog != "cmd" and any(ENCODED.fullmatch(w) for w in words[1:]):
                found.append(("refuse", cwd, "", "an encoded PowerShell command cannot be read"))
            elif DESTRUCTIVE.search(" ".join(words[1:])):
                found.append(("refuse", cwd, "", "the guard does not read a command handed to PowerShell or "
                                                 "cmd; run git directly"))
            continue
        if prog not in ("git", "gh"):
            at = next((i for i, w in enumerate(words) if program(w) in ("git", "gh")), None)
            if prog in DATA or at is None:
                continue  # printed or searched text, not a git command
            words = words[at:]  # an unknown program may run git with these words, so check them
        more = git_targets(words, cwd)
        found += [("refuse", ".", "", lost)] if more and lost else more
    if any(t[0] != "refuse" for t in found) and REPO_ENV.search(command):
        return [("refuse", cwd, "", ELSEWHERE)]
    if not powershell and any(t[0] == "worktree" for t in found) and bare_backslash(command):
        return [("refuse", cwd, "", BACKSLASH)]
    return found
