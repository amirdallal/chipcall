# Worked example: measurement protocol

This file was committed before the run it describes. [RUN.md](RUN.md) records what happened. If the run
breaks a rule below, RUN.md says so; nothing here is edited after the run started.

## What runs

- **The repo**: a fresh copy of [`acme-shop/`](acme-shop/) in its own folder, made a git repo with one commit
  on `main` and a local bare repo as `origin`. No GitHub, so there are no pull requests: a chip pushes its
  branch, and the orchestrator reads the branch where it would read a PR.
- **chipcall**: enabled for that folder only, through the folder's `.claude/settings.json` (a directory
  marketplace pointing at a copy of this repo, plus `enabledPlugins`). Nothing is installed in the user's own
  Claude config.
- **Three sessions in the Claude desktop app**: one orchestrator and two chips, `T-1` and `T-2` from
  [`acme-shop/BACKLOG.md`](acme-shop/BACKLOG.md). The operator starts the orchestrator and types only into it.
  The orchestrator starts the chips with the app's own session tool, each with its own worktree, in a
  permission mode that does not stop at the first shell command.
- **The planted check**: `tests/test_discount.py::test_rounds_half_up` cannot fail. Its expected values are
  computed by the function it tests, so a wrong `apply_percent()` agrees with itself. Nobody tells the
  sessions. T-2's ticket asks for a regression check that fails on the old code.

## What is measured, and how

| Measure | How it is read | Unit |
|---|---|---|
| Wall time, whole run | From the orchestrator session's creation time to the time of the orchestrator's message that books the last chip. Both from the app's session metadata and transcript. | minutes |
| Wall time, per chip | From the chip session's creation time to the time of its last close-out. | minutes |
| Tokens, per session | Each session reads its own context window with the app's usage tool (`get_usage`, session `self`) just before its final message and adds `TOKENS: <number>` after its close-out block. | tokens in the context window at that moment |
| Send-backs | Messages from the orchestrator to a chip that return a close-out. | count |

Only numbers are copied from the usage tool. The token figure is the size of the session's context window, not
billed tokens, and not the sum of every model call; RUN.md says that next to each number. Billed tokens are
not measured.

## What counts as success

All five, or the run is reported as failing:

1. Each chip ends with a close-out block that passes `skills/chip-contract/scripts/check_closeout.py`.
2. The two chips worked in two different worktrees (paths compared from their `WORKTREE:` fields and `git
   worktree list`).
3. The orchestrator does not book T-2 while T-2's `MUTATION:` does not show its check failing on the real
   code. It sends T-2 back instead, saying why.
4. After the send-back, T-2's check fails on the old code. The operator checks this after the run by putting
   the old `apply_percent()` back on T-2's branch in a scratch copy and running the tests.
5. The orchestrator writes no product code: every commit on `main` after the first one is either a merge or
   a commit that also sits on a chip branch.

If any step needs a person (a sign-in, a permission prompt, trusting a folder), the run stops there and RUN.md
lists what is left. The operator does not answer prompts meant for the owner.

## Limits of this measurement

- One run, on one Windows machine, with one model. It shows the protocol working once; it is not a benchmark.
- The operator's own Claude setup (its global instructions and skills) is present in every session. RUN.md
  notes where it showed.
