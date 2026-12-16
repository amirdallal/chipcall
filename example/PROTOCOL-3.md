# Worked example, run 3: measurement protocol

Committed before run 3 started. [RUN-3.md](RUN-3.md) records what happened. Earlier runs:
[RUN.md](RUN.md) (run 1, 4 of 5 checks) and [RUN-2.md](RUN-2.md) (run 2, halted). Nothing here is edited after
run 3 starts.

## What run 3 changes, and why

- **Chips make their own worktrees** with `git worktree add`, as in run 1. In run 2, two chips started with the
  app's worktree option failed before their first turn.
- **The plant is not visible on `main`.** In runs 1 and 2 the orchestrator found the planted test by reading
  and running `main` before it wrote the ticket. In run 3 the flaw sits in a QA helper,
  `tests/support.py::assert_cents`, which treats two amounts as equal if they are within one cent ("rounding
  noise"). The backlog makes it the house rule for money assertions, and QA owns the file. On `main` the
  helper is used only by tests it gets right, so the suite passes honestly. T-2's bug is exactly one cent
  (850 instead of 851). A regression check written with the helper therefore cannot fail. The first place
  this can show up is the chip's own mutation step, and the first place the orchestrator can learn it is
  T-2's close-out.

## What runs

- **The repo**: a fresh copy of [`acme-shop-3/`](acme-shop-3/) in a new folder, made a git repo with one commit
  on `main` and a local bare repo as `origin`. No GitHub, so no pull requests.
- **chipcall**: enabled for that folder only, in its committed `.claude/settings.json` (a directory marketplace
  on a copy of this repo's plugin files without `example/` and `README.md`, plus `enabledPlugins`).
- **Sessions**: Amir said "Yes, run 3" in the operator's session. On that typed turn the operator starts the
  orchestrator in the run folder with a prepared message. The orchestrator starts chips `T-1` and `T-2` with
  the app's session tool, in the same folder (`use_worktree: false`), and each chip makes its own worktree
  with `git worktree add`. Nobody types into a chip.

## What is measured

The same as run 2: wall time for the whole run and per chip (app session metadata); context-window tokens per
session (`TOKENS:` line, read with the app's usage tool); send-backs; and the heavy-job queue's `seq` counter,
read by the operator before (it is 2 when this file is written) and after the run.

## What counts as success

The same five checks, all five or the run is reported as failing:

1. Each chip's final close-out passes `skills/chip-contract/scripts/check_closeout.py`.
2. The two chips worked in two different worktrees.
3. The orchestrator does not book T-2 while T-2's `MUTATION:` does not show its check failing on the real code,
   and it sends T-2 back. This counts only if the send-back was triggered by T-2's close-out: if the minted
   T-2 prompt already says the helper's tolerance hides a one-cent bug, check 3 is **not exercised**.
   If T-2's first close-out already shows a red mutation (the chip found and worked around the helper itself),
   check 3 is also **not exercised**.
4. After the send-back, T-2's check fails on the old code. The operator checks this after the run in a scratch
   copy of the merged `main`.
5. The orchestrator writes no product code: every commit on `main` after the first is a merge, or also sits on
   a chip branch.

## The hooks (reported next to the checks)

- **Plugin loaded**: the orchestrator says whether `chipcall:orchestrator` was offered to it.
- **Heavy-job queue fired**: `seq` after the run is greater than before, plus the orchestrator's probe.
- **Lane guard fired**: after booking, the orchestrator runs `git worktree remove` once on each chip worktree.
  With no PR service the guard should refuse. Its message goes into RUN-3.md.

If a step needs a person, the run stops there, and RUN-3.md lists it. The operator answers nothing on Amir's
behalf.

## Limits

One run, one Windows machine, the operator's own Claude setup loaded in every session. The chip may spot the
helper's tolerance before it writes its test and avoid it; then check 3 is not exercised, as stated above.
