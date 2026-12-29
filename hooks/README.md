# Hooks: the heavy-job queue and the lane guard

Two Claude Code hooks enforce what a written rule alone does not. Both are Python 3, standard library
only, and run on Windows, macOS and Linux.

| Hook | Event | What it does |
|---|---|---|
| `heavy_job_queue.py acquire` | PreToolUse (Bash, PowerShell) | Lets at most N heavy commands run at once on the machine, first come first served |
| `heavy_job_queue.py release` | PostToolUse, PostToolUseFailure | The call that holds a slot frees it |
| `heavy_job_queue.py end` | Stop, SubagentStop, SessionEnd | Frees the slot an agent left behind |
| `lane_guard.py` | PreToolUse (Bash, PowerShell) | Refuses to delete a worktree or branch whose pull request has not merged |

`scripts/lane.py close` is the supported way to close a lane. Creating worktrees is not part of this kit:
use your agent's own worktree support or `git worktree add`.

## Wiring

A plugin wires these in `hooks/hooks.json`. In a settings file it looks like this (`<kit>` is where the
kit lives; a plugin uses `${CLAUDE_PLUGIN_ROOT}`). On Windows write `python` (or `py -3`) where it says
`python3`. If `<kit>` has a space in it, put the script path in escaped quotes, as in
`"python3 \"<kit>/hooks/lane_guard.py\""`.

```json
{
  "hooks": {
    "PreToolUse": [
      {"matcher": "Bash|PowerShell", "hooks": [
        {"type": "command", "command": "python3 <kit>/hooks/lane_guard.py", "timeout": 60},
        {"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py acquire", "timeout": 150}
      ]}
    ],
    "PostToolUse": [
      {"matcher": "Bash|PowerShell", "hooks": [
        {"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py release", "timeout": 30}]}
    ],
    "PostToolUseFailure": [
      {"matcher": "Bash|PowerShell", "hooks": [
        {"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py release", "timeout": 30}]}
    ],
    "Stop": [{"hooks": [{"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py end", "timeout": 30}]}],
    "SubagentStop": [{"hooks": [{"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py end", "timeout": 30}]}],
    "SessionEnd": [{"hooks": [{"type": "command", "command": "python3 <kit>/hooks/heavy_job_queue.py end", "timeout": 30}]}]
  }
}
```

The plugin's commands run under bash and start one interpreter per call. They pick the first of `python3`,
`python` and `py -3` that `command -v` finds, and skip a Windows Store stub under `WindowsApps`, which finds
itself on PATH but runs nothing. If none is found, the command prints one line to stderr (the lane guard and
the heavy-job queue are off; install Python 3) and exits 0, so your command still runs. After an install,
check that `python3 --version` works.

Keep the `acquire` timeout well above `max_wait_seconds`. A hook that runs out of time is killed, and the
command then runs without a slot.

## The heavy-job queue

Several sessions on one machine each start a test suite or a build. Run together, they slow each other
down until some time out, and a timed-out run gets retried, which makes it worse. The queue lets N run
and makes the rest wait their turn.

Each rule comes from a way the simpler version failed:

- **Wait in line, then retry with your place kept.** A lock that simply refused made sessions retry
  blind, and a newcomer could beat a session that had waited for an hour. Now each agent holds a ticket.
  It waits up to `max_wait_seconds`, then gets a deny that says "retry the same command". A retry within
  `keep_place_seconds` finds the same ticket, so it keeps its place. A retry after that goes to the back of
  the line, so an old ticket cannot jump ahead of agents that kept waiting.
- **Short waits.** A hook that blocks for many minutes makes the app look hung. The wait is short and the
  deny explains itself.
- **Only the holder releases.** When any session's finished command released the lock, it freed a slot
  someone else held. Now a slot is freed only by the same tool call, from the same agent, that took it.
- **Background runs hold until they exit.** A backgrounded command reports back the moment it starts, so
  releasing then freed the slot while the run went on. Now the release records the processes the
  session's shell started for that command (with their start times, so a reused process id does not
  count) and the slot frees when all of them have exited. The command has to match a process's command
  line as whole words, so a sibling running `npm test:other` is not taken for `npm test`. On Claude Code
  with Git Bash, a background shell's command line may not contain the command text, so no process
  matches and the run may get only the short `unknown_background_minutes` hold. This was seen once and
  not measured.
- **A failed command does not leak its slot for long.** A command that fails, is refused or is
  interrupted may get no PostToolUse. `PostToolUseFailure` releases it, and `end` frees what an agent
  left when it stops. The agent's next command frees nothing: it may run while the agent's heavy job still
  runs, and freeing the slot then would let a second heavy job start beside it. A slot that none of these
  free is held until it expires: the call's timeout plus `foreground_margin_seconds` (60 s by default).
  That is 3 minutes with Claude Code's default 2-minute timeout and 11 minutes at its 10-minute maximum,
  more if `BASH_MAX_TIMEOUT_MS` raises it.
- **Everything expires.** A foreground slot lasts at most the call's own timeout (Claude Code's limits,
  raised by `BASH_DEFAULT_TIMEOUT_MS` and `BASH_MAX_TIMEOUT_MS`, are read too) plus a margin. A
  background slot lasts `background_hold_minutes` from when it was granted. When no process could be
  found to watch, or one of them has no readable start time, it lasts `unknown_background_minutes` from
  the moment the run went to the background instead. Tickets of agents that went away expire after
  `ticket_ttl_seconds`.
- **Fail open, but not too soon.** A busy lock, even on the first look, makes the hook wait and look
  again. Only when the lock stays busy (or a Windows file stays held) for the whole `max_wait_seconds`
  does the command run without a slot. A queue folder that is a link or belongs to another user, and any
  other error the queue does not expect, let the command run at once, with a note on stderr.
  A `state.json` that does not parse is moved to `state.json.bad`, with a note on stderr, and the queue
  starts empty; slots it held are lost, so their jobs can overlap the next ones until they finish. A user
  config that does not parse, has a known key with a value of the wrong type, or a pattern that is not
  a valid regular expression is ignored with a note, and the defaults apply. Keys the queue does not
  know (a `_comment`, say) are left alone. A `CHIPCALL_QUEUE_SLOTS` that is not a number is ignored with
  a note.

An agent is the session plus the subagent id, so a subagent waits on its own and never frees its parent's
slot.

State lives in one JSON file in a per-user folder on local disk: `%LOCALAPPDATA%\chipcall\queue` on
Windows, `~/Library/Caches/chipcall/queue` on macOS, `$XDG_CACHE_HOME/chipcall/queue` (or
`~/.cache/chipcall/queue`) on Linux. It is not the temp folder, because TMP and TMPDIR can differ between
sessions, which would split the queue. Every change happens under an operating-system file lock
(`fcntl.flock` or `msvcrt.locking`), which the system drops if a hook dies. Network folders are not
supported. `CHIPCALL_QUEUE_DIR` moves the folder. The file holds owners, tool call ids, times and process
ids, never the command text, which can carry a token.

### Config

The shipped `hooks/heavy_jobs.json` holds the defaults. To change them, write only the keys you want in
`~/.chipcall/heavy_jobs.json`, or point `CHIPCALL_HEAVY_CONFIG` at a file. `CHIPCALL_QUEUE_SLOTS` overrides
`slots` for one machine.

| Key | Default | Meaning |
|---|---|---|
| `slots` | 1 | Heavy commands that may run at once |
| `max_wait_seconds` | 90 | How long `acquire` waits before the "retry" deny (at most 120, so the hook ends inside its 150 s timeout) |
| `poll_seconds` | 2 | How often a waiting hook checks |
| `live_seconds` | 15 | A ticket checked within this long counts as waiting now |
| `keep_place_seconds` | 30 | How long a denied agent's place is held for its retry |
| `ticket_ttl_seconds` | 900 | When an abandoned ticket is dropped |
| `foreground_margin_seconds` | 60 | Added to the call's timeout for a foreground slot's expiry |
| `background_hold_minutes` | 120 | Longest hold for a background run with known processes |
| `unknown_background_minutes` | 10 | Hold for a background run with no process found, or one with no start time |
| `always_heavy` | pytest, vitest, jest, ... | Programs that are heavy whatever their arguments |
| `runners` | npm, pnpm, python, cargo, go, make, ... | Programs that are heavy when an argument matches a pattern |
| `patterns` | `\btest`, `\bbuild\b(?!\.)`, ... | Regular expressions, matched without case against the runner's arguments |

A versioned interpreter counts as its plain name: `python3.11` and `/usr/bin/python3.15` match `python3`
and `python`. The build pattern skips file names, so `npm run build` is heavy and `node build.js` is
not. Inline code is not matched either: what follows `-c` for `python` and `py`, or `-e`, `-p`,
`--eval` and `--print` for `node` and `bun`, when that flag comes before any script or `-m` module. So
`python -c "print('test')"` is not heavy, and `python -m coverage run -p -m pytest` still is.

The command is split into simple commands first. Quoted text and heredoc bodies stay data, so
`git commit -m "fix npm test"` and `grep vitest` are not heavy. `bash -c "..."` and `eval` are looked
inside; keywords (`if`, `do`, `!`) and wrappers (`env`, `timeout`, `nice`, `sudo`, `xargs`) are skipped to
reach the real program. Keep dev servers and watchers
out of the list: they never exit, so they would hold a slot until it expires.

## The lane guard

A lane is one task's worktree and branch. Deleting the branch of a pull request that is still open closes
that pull request on GitHub, and the work looks abandoned. Deleting a branch before its work landed loses
the work. Git alone cannot tell whether work landed: a squash merge leaves the branch's commits off the
main branch. Only GitHub knows, so the guard asks it through `gh`.

It runs for both the Bash and the PowerShell tool, on every command, and watches `git worktree remove`,
`git branch -d`/`-D`/`--delete`, `git push --delete`/`-d` (also inside a cluster like `-fd`),
`git push <remote> :<branch>` and `+:<branch>`, `git push --prune`/`--mirror` and
`gh pr close --delete-branch`. `Git` and `GIT` count as `git`.

- **Merged first.** A branch may be deleted only when a PR from it MERGED and no PR from it is OPEN. An
  open PR wins over a merged one: a second PR can reuse the branch of a merged first one.
- **Only on the repository `gh` checks.** `gh` looks for pull requests in the one repository it resolves
  for the checkout (`gh repo view`). A remote branch is deleted only when every URL of the remote, fetch
  and push, names that same host, owner and repository (https or ssh form, any case), so the tip the
  guard reads and the delete both reach it. A fork, a mirror on another host, a local path, a URL typed
  in place of a remote name, or a failed lookup is refused; `lane.py close --delete-remote` deletes on
  `origin`.
- **Nothing after the merge.** The branch's tip (the local one, or the remote one for a remote delete)
  must be the merged PR's head or inside it. Commits made after the merge, or a branch name reused for new
  work, would otherwise be lost. If the PR's head is not available locally, the guard fetches it once.
- **Empty branches may go.** A branch that never had a PR and has no commit that another branch or
  remote lacks loses nothing, so it is allowed. Branches deleted by the same command do not count as that
  other branch: two branches holding the same commits cannot vouch for each other.
- **No unsaved files.** A worktree with changed or untracked files is never removed, `--force` or not,
  the same rule `lane.py close` applies.
- **Fail closed.** No `gh`, a failed lookup, `gh` output that is not a list of pull requests, 100 or
  more pull requests on one branch (an open one could be past the page), a branch tip git cannot read, a
  name it cannot read (`$BRANCH`, a glob, names fed by `xargs`), an unclosed quote, a `cd` to a path it
  cannot read, a worktree path git does not list: the command is refused and nothing is deleted.
- **Time.** All `gh` and `git` calls share one 45 second budget, and each call waits at most for what
  is left of it. Out of time means refused. The wiring kills the hook at 60 seconds, and a killed hook
  lets the command run, so the budget stops well before that.
- **Which repository.** `cd <path>` earlier in the command moves the check to that repo. `~` and Git
  Bash's `/c/...` paths are understood. The guard does not try to follow `--git-dir`, `--work-tree`,
  `GIT_DIR`, `pushd`/`popd`, or a `cd` inside `( )`, `$( )` or `bash -c`: a delete in a command that uses
  one of them is refused.
- **Hidden commands.** `bash -c`, `-lc`, `-ec` and the like (also after `wsl`), and `eval`, are opened
  and read, two levels deep; deeper is refused. A line continuation is joined first. Abbreviated options
  git accepts, such as `--del`, count. A delete passed to `powershell`/`pwsh -Command` or `cmd /c` is
  refused rather than read, and so is any `-EncodedCommand`. So is a delete written anywhere in a command
  that also uses `$( )`, backticks, `iex`, or pipes or heredocs text into a shell.
- **Paths.** Under Bash an unquoted backslash path (`C:\work\lane`) loses its backslashes, so a worktree
  removal with one is refused: use a forward-slash path. Under the PowerShell tool a backslash is an
  ordinary path character and works.
- **What passes.** A command only printed or searched (`echo git branch -D x`, `grep`), a `#` comment,
  redirections such as `2>&1` or `>/dev/null` (not read as names), a `git push --dry-run`/`-n`, and
  deleting a tag. A tag named `refs/tags/<name>` passes as it is. A bare name that is a local tag passes
  only when the remote, asked with `git ls-remote` at each of its push URLs, has no branch of that
  name; if the remote cannot be asked, it is refused. A `git` word handed to any other program
  (`find -exec`) is still checked.
- **Refused on purpose, though harmless.** Any delete after a `cd` inside `( )`; a delete in a command
  that mentions `GIT_DIR` anywhere, even in a commit message; PowerShell `if (...) { git branch -D b }`,
  where `}` reads as a branch name. Run the delete on its own line instead.
- **Not watched at all.** `git update-ref -d`, `gh api -X DELETE .../git/refs/...`, `rm -rf <worktree>`
  followed by `git worktree prune`, `git branch -M`/`-f` and `git checkout -B` (which overwrite a
  branch). These get past the guard.
- A detached worktree is allowed only if its commit is on some branch.

### Closing a lane with no GitHub remote

Only GitHub can say a PR merged. In a repo with no GitHub remote, or without `gh`, the guard can never see
a merged PR, so it refuses every worktree or branch removal. There is no bypass switch, on purpose. Close
the lane by hand, from a terminal outside Claude Code, in your primary checkout with `main` checked out and
up to date:

```
git worktree remove <path>
git branch --unset-upstream <branch>
git branch -d <branch>
```

`git branch -d` refuses a branch that is not merged, but it compares the branch with its upstream when it
has one, not with `main`. A branch pushed to `origin` but never merged into `main` passes that check and
is deleted. `--unset-upstream` takes the upstream away (it may say there is none), so `-d` compares with
`main`, the branch you have checked out. If `-d` still refuses, git cannot see the work on `main`; a squash
or rebase merge looks like that too. Keep the branch in that case: a leftover branch costs nothing, and
`-D` would delete work you have not checked.

The guard catches accidents. It is not a security boundary: `rm -rf` on a worktree folder, a script, or
`git update-ref -d` gets past it. A pull request closed without merging keeps its branch until a person
deletes it by hand.

### lane.py

```
python3 scripts/lane.py close  --path <worktree> [--repo <checkout>] [--branch <name>] [--delete-remote] [--dry-run]
python3 scripts/lane.py status --repo <checkout>
```

On Windows type `python` (or `py -3`) where it says `python3`. The lane guard's refusals name the
command with a Python that runs on your machine.

`close` applies the same checks, and also refuses the primary checkout, a locked worktree, a worktree with
changed or untracked files, and a worktree your shell is standing in. With `--delete-remote` it also asks
`origin` for its copy of the branch first, and refuses if that copy has commits the merged PR does not
have, or if `origin` cannot be reached. Then it deletes, in this order: the branch on `origin` (only if it
still points where it did when checked; if GitHub already deleted it, the output says so), the worktree,
and the local branch (only if it still points at the commit that was checked). If anything moved, it stops
there, keeps the rest, and says what it did in `done`. Run it again to finish. If the folder is gone, add
`--repo <checkout>`; if git no longer lists the worktree at all, add `--branch <name>` too. The guard's deny
message names this script by its full path. `status` lists every lane with its PR state and what `close`
would do; `--repo` can be the primary checkout or any of its worktrees. Both print JSON; exit 0 is done,
1 is refused, 2 is a usage error or a missing `gh` (install it from https://cli.github.com, then
`gh auth login`).

## Tests

```
python -m unittest discover -s tests/hooks
```

The tests run each hook as a real process in temp folders and never touch your settings. The lane tests
use a throwaway git repo and a fake `gh` on PATH that answers OPEN, MERGED or CLOSED.
