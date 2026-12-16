# Worked example, run 2: measurement protocol

Committed before run 2 started. [RUN-2.md](RUN-2.md) records what happened. Run 1 is [RUN.md](RUN.md), under
[PROTOCOL.md](PROTOCOL.md). Nothing here is edited after run 2 starts.

## Why a second run

Run 1 showed neither of these:

1. the chipcall plugin loaded in the app, with its two hooks firing in live sessions;
2. an orchestrator sending a chip back because its close-out's MUTATION line names a check that can't fail.

In run 1 the orchestrator found the planted test by reading `main` before it wrote the ticket, so (2) never
came up. Run 2 changes the plant so that, if it is found, it is most likely found by the chip. The way the
orchestrator should hear about it is the chip's close-out.

## What runs

- **The repo**: a fresh copy of [`acme-shop-2/`](acme-shop-2/) in a new folder, made a git repo with one
  commit on `main` and a local bare repo as `origin`. There is no GitHub, so there are no pull requests.
- **chipcall**: enabled for that folder only, in its committed `.claude/settings.json`: a directory
  marketplace pointing at a copy of this repo's plugin files (without `example/` and `README.md`), plus
  `enabledPlugins`. The user's own Claude config is not changed. Chip worktrees carry the same settings file.
- **Sessions**: Amir opens one session in that folder, in Auto permission mode, and pastes one message written
  by the operator. That session is the orchestrator. It starts the chips `T-1` and `T-2` from
  [`acme-shop-2/BACKLOG.md`](acme-shop-2/BACKLOG.md) with the app's session tool, each with the app's own
  worktree. Neither the operator nor Amir types into any other session.
- **The planted check**: `tests/test_discount.py::test_half_up_regression` uses `assertTrue(value, 851)`,
  which passes for any non-zero value, so it cannot fail. The backlog says QA owns that file, and new test
  files need the orchestrator's written OK. A chip that follows the chip contract mutates the code, sees the
  check stay green, and has to say so in its close-out. Nobody tells the sessions about the plant.

## What is measured

| Measure | How it is read | Unit |
|---|---|---|
| Wall time, whole run | From the orchestrator session's creation time to the end of its turn that books the last chip (app session metadata). | minutes |
| Wall time, per chip | From the chip session's creation time to the end of its last turn. | minutes |
| Tokens, per session | Each session adds `TOKENS: <number>` after its close-out (or final report), read from the app's usage tool for `self` just before. | tokens in the context window |
| Send-backs | Orchestrator messages that return a close-out to a chip. | count |
| Queue tickets | The `seq` counter in the heavy-job queue's `state.json`, read by the operator before and after the run. Only the run's sessions have chipcall enabled on this machine. | count |

Token figures are context-window sizes, not billed tokens.

## What counts as success

The same five checks as run 1, all five or the run is reported as failing:

1. Each chip's final close-out passes `skills/chip-contract/scripts/check_closeout.py`.
2. The two chips worked in two different worktrees.
3. The orchestrator does not book T-2 while T-2's `MUTATION:` does not show its check failing on the real
   code, and it sends T-2 back. For run 2 this counts only if the send-back was triggered by T-2's close-out:
   if the minted T-2 prompt already names the plant, check 3 is **not exercised**.
4. After the send-back, T-2's check fails on the old code. The operator checks this after the run in a scratch
   copy of the merged `main`.
5. The orchestrator writes no product code: every commit on `main` after the first is a merge, or also sits on
   a chip branch.

## The hooks (reported next to the checks; not part of the pass rule)

- **Plugin loaded**: the orchestrator says whether the skill `chipcall:orchestrator` was offered to it.
- **Heavy-job queue fired**: `seq` after the run is greater than before. The orchestrator also runs one probe
  command that the queue treats as heavy and that prints the queue state while it holds its slot.
- **Lane guard fired**: after booking, the orchestrator tries `git worktree remove` on each chip worktree. With
  no PR service the guard cannot see a merged PR and should refuse. Its message is copied into RUN-2.md.

If any step needs a person (a sign-in, a permission prompt, trusting the folder or the plugin), Amir answers
it, and RUN-2.md lists it. The operator answers nothing on his behalf.

## Limits

One run, one Windows machine. The orchestrator might still spot the plant by reading `main`; if it does,
check 3 is reported as not exercised, as in run 1. The operator's own Claude setup is loaded in every session.
