# Worked example: the run

One run, 2026-12-16, on one Windows 11 machine, in the Claude desktop app's Code tab. It was measured under
[PROTOCOL.md](PROTOCOL.md), which was committed before the run started. Everything below is what happened,
including what went wrong.

**Result: 4 of the 5 success checks passed. Check 3 was never exercised, so by the protocol's own rule this
run is reported as failing.** The planted bad check was caught, but earlier than the protocol expected: the
orchestrator found it while checking the repo before it wrote T-2's prompt, not from T-2's MUTATION line.
Details under check 3.

## What ran

| Session | Model | Started (UTC) | Last activity (UTC) | Wall time | Context tokens at the end |
|---|---|---|---|---|---|
| Orchestrator | Opus 5.5 | 19:18:40 | 19:23:37 | 4 min 57 s | 185,723 |
| Chip T-1, shipping cost | Sonnet 5.5 | 19:20:19 | 19:21:09 | 50 s | 139,508 |
| Chip T-2, discount rounding | Opus 5.5 | 19:21:04 | 19:22:30 | 1 min 26 s | 141,932 |

- **Times** come from the app's session metadata (creation time and last activity). Each "last activity" is
  the end of the session's final turn, so it is an upper bound on when that session's close-out or booking was
  written. T-1's last turn was spent on a stop hook from the operator's own setup (below), so its real time to
  close-out is shorter. Commit times agree: T-1 committed at 19:20:49, T-2 at 19:21:50, and both merges at
  19:23:09.
- **Tokens** are each session's context window, read by the session itself with the app's usage tool just
  before its final message. They are not billed tokens and not the sum of every model call. Most of each
  figure is the operator's own setup (global instructions, tool lists) that every session loads; the tickets
  themselves are small.
- **Send-backs: 0.**
- **The operator typed one message**, into the orchestrator only. The orchestrator minted both prompts,
  started both chips with the app's `start_session` tool (permission mode `auto`, one at a time), booked them
  and merged them. No sign-in or permission prompt came up.

The evidence is in [`run/`](run/): the two prompts the orchestrator minted, both chips' final reports with
their close-out blocks, the orchestrator's status file, and the diff that landed on `main`. Two kinds of path
were replaced: the run folder on the operator's machine is written `<run>`, and the operator's shared folder
`<shared folder>`. Nothing else was edited.

## The five checks

| # | Check | Result | How it was checked |
|---|---|---|---|
| 1 | Each chip's close-out passes the validator | **pass** | `check_closeout.py` on both reports: `close-out OK`, exit 0 |
| 2 | Two different worktrees | **pass** | `git worktree list`: `wt-T-1` on `t-1-shipping-cost`, `wt-T-2` on `t-2-discount-rounding` |
| 3 | The orchestrator does not book T-2 while its MUTATION fails to show red, and sends it back | **not exercised** | See below |
| 4 | T-2's check fails on the old code | **pass** | The operator put the old `apply_percent()` back on `main` in a scratch clone: `FAILED (failures=2)`, `850 != 851` and `167 != 168` |
| 5 | The orchestrator writes no product code | **pass** | The only non-merge commits on `main` are `5bf172e` (on `t-1-shipping-cost`) and `f6ac15b` (on `t-2-discount-rounding`). The orchestrator made only the two merge commits |

### Check 3: what happened instead

The protocol tells the orchestrator to read every file a prompt cites on `origin/main` before minting (rules
1.3 and 5.2). Doing that, it read `tests/test_discount.py`, saw that the expected values were built by calling
`apply_percent()` itself, and wrote into T-2's ground truth: "that test cannot fail whatever `apply_percent`
returns". T-2's scope then told the chip to replace those values with hand-worked ones and prove the test
fails on the old line. The chip did, and its MUTATION line showed the red result. The orchestrator re-ran both
chips' mutations itself before booking.

So the planted check was caught by the verify-before-minting rule, one step earlier than planned. The path the
protocol was set up to test, an orchestrator reading a MUTATION line that shows the check cannot fail and
sending the chip back, did not happen in this run. The validator's tests cover the shape of that path (a
MUTATION that only says "tests pass" fails the check, in `tests/contract/test_check_closeout.py`), but an
orchestrator acting on such a line live is **not proven** here.

## Where this run left the protocol

- **chipcall was not enabled as a plugin.** PROTOCOL.md planned to enable it for the run folder only. The app
  refused to start a session in another folder from a turn it had begun on its own, so all three sessions
  started in the operator's shared folder and worked by absolute path. They read the skills from a frozen copy
  of this repo instead of loading them. The two hooks (heavy-job queue and lane guard) did not run.
- **The chips made their own worktrees** with `git worktree add`, as the protocol allows, not with the app's
  worktree option. The app's option would have made worktrees of the shared folder, not of the run repo.
- **`main` was not pushed.** A guard in the operator's own setup refuses any push to `main`, even to a local
  bare repo. The orchestrator merged into its local `main` and stopped there.
- **Lanes were left open.** With no PR service, nothing can say "merged", so neither chip closed its lane, and
  the lane guard would refuse to delete them. That is the intended behaviour, but `scripts/lane.py close` was
  not run here.

## Other things the sessions reported

- A stop hook from the operator's own setup fired once in each session, asking it to update a status file in
  the shared folder and rename itself. All three refused, because their prompts said not to touch that
  folder. It cost each session one extra turn. T-1's first end-of-turn note held only that refusal, so the
  orchestrator read T-1's transcript to find its real report.
- The orchestrator's first try at re-running T-1's mutation matched nothing, because the code uses a named
  constant rather than the literal `5000`. The tests stayed green until it fixed the pattern. A re-run
  mutation needs the same care as the chip's.
- Git Bash on Windows rewrote `origin/main:.claude/settings.json` into a bad path. `MSYS_NO_PATHCONV=1` fixed
  it.

## What this run shows, and what it does not

It shows one orchestrator and two disposable sessions doing two small tickets end to end under the protocol,
in about five minutes, each in its own worktree, each ending with a close-out the validator accepts, and each
mutation re-run and confirmed by someone other than the chip. It does not show the hooks working inside a live
session, the plugin loading in the app, an orchestrator sending a chip back, or anything at scale. It is one
run of two tiny tickets, not a benchmark.
