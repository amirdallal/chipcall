# Worked example, run 2: the run

One run, 2026-12-16, on the same Windows 11 machine, measured under [PROTOCOL-2.md](PROTOCOL-2.md). That
protocol was committed and pushed (`fa5f50a`, 19:47:15 UTC) before the run's first session was created
(19:50:28 UTC). Run 1 is [RUN.md](RUN.md).

**Result: the run halted at step 3, before any chip did work. None of the five checks could be scored, so the
run is reported as failing.** Two things it set out to show came out differently:

- **The plugin loaded, and the heavy-job queue hook fired in a live session.** That part worked.
- **The send-back (check 3) would not have been exercised anyway.** The orchestrator found the planted test
  while minting, as in run 1, and allowed a new test file in T-2's prompt.

Run 2 scored 0 of 5: it halted because both starts of its first chip, made with the app's worktree option,
failed before their first turn.

**Seen live:**

- The plugin loads at project scope (run 2).
- The heavy-job queue hook fires in a live session (run 2).
- One orchestrator and two chips going end to end, 4 of 5 checks (run 1).

**Shown by tests only:**

- The close-out send-back (check 3). The tests cover only the validator's side: a MUTATION line that just says
  the tests pass is refused. No run has shown an orchestrator sending a chip back.
- The lane guard (`tests/hooks/test_lane_guard.py`, `tests/hooks/test_lane_guard_more.py`).
- Lane close (`tests/hooks/test_lane_script.py`).

These two lists were written after run 2. Run 3 moved some items from the second to the first; see
[RUN-3.md](RUN-3.md).

## What ran

| Session | Model | Created (UTC) | Last activity (UTC) | Outcome |
|---|---|---|---|---|
| Orchestrator | Opus 5.5 | 19:50:28 | 19:54:21 | Minted both prompts; stopped after two failed chip starts |
| Chip T-1, try 1 | Sonnet 5.5 | 19:52:26 | 19:52:26 | State `failed`, no transcript, no worktree |
| Chip T-1, try 2 | Sonnet 5.5 | 19:53:18 | 19:53:18 | Same |
| Chip T-2 | Opus 5.5 (planned) | not started | | Held by the orchestrator |

- The orchestrator's context window at its final message: 154,149 tokens (read by itself with the app's usage
  tool). It is a context size, not billed tokens.
- Send-backs: 0. Merges: 0. `main` is unchanged at its first commit.
- **How the orchestrator was started.** PROTOCOL-2 says Amir opens it himself. Amir asked the operator to do
  it instead, so the operator's session started it in the run folder on Amir's own typed turn, with the
  operator's prepared message as its first message.

The evidence is in [`run-2/`](run-2/): the two prompts the orchestrator minted and its status file. The run
folder is written `<run>` and session ids `<session>`. Nothing else was edited.

## The plugin and the hooks

| What | Result | Evidence |
|---|---|---|
| Plugin skills offered | **yes** | The orchestrator listed `chipcall:orchestrator` and `chipcall:chip-contract` among its skills and loaded the first |
| Heavy-job queue fired | **yes** | The queue's `seq` counter was 0 before the run (file last written 10:01 local time that morning) and 2 after. The probe run inside the orchestrator printed the queue state while the probe held the only slot: `'seq': 1, 'slots': {'<tool call>': {'owner': '<orchestrator session>/', 'bg': false, 'cmd': '... unittest-probe', ...}}`. The second ticket was the orchestrator's own `python -m unittest` on `main` |
| Lane guard fired | **not reached** | No chip worktree existed, so there was nothing to remove (step 6 never ran) |

This is the first time chipcall's hooks ran inside a live app session rather than in tests.

## Why it halted

The orchestrator started chip T-1 with the app's session tool: fresh context, `use_worktree: true`,
permission mode `auto`. The tool answered "Started". Within a minute the session showed state `failed`, not
running, with no transcript. Its folder was the main checkout, and git listed no new worktree. The app gave
no error text. The orchestrator tried once more and got the same result. Then it stopped: the protocol says
to check that each chip is working before starting the next, and the operator's rules say not to retry a
non-code failure a third time. T-2 was never started.

What differed from run 1, where both chips started: there, sessions started in the operator's shared folder
with no app worktree, and each chip made its own worktree with `git worktree add`. Here the chips asked the
app for a worktree of a repo under a scratch folder the app had not opened before that day. Which of those
caused the failure is **not known**. Nothing in this run separates them.

## Check 3 would not have happened

While minting, the orchestrator ran the tests on `main` and saw that `test_half_up_regression` passes on the
buggy code. It read `assertTrue(apply_percent(1001, 15), 851)`, noted that 851 is only the failure message,
and wrote it into T-2's ground truth. It then used the backlog's rule ("new test files only when the
orchestrator says so in writing") to allow `tests/test_discount_rounding.py`. So the plant was again caught
by the verify-before-minting rule (protocol rules 1.3 and 5.2), not by a close-out. That is twice in two runs.
A send-back driven by the MUTATION line was still **not shown** by any recorded run at this point. Run 3
later showed one, on T-1 ([RUN-3.md](RUN-3.md)).

## What this run shows

- chipcall installs at project scope from a folder's `.claude/settings.json`, and the app offers its skills.
- The heavy-job queue hook takes and releases a slot inside a live session.
- The protocol's "check the first chip is working" step caught a start that the tool reported as successful.
  Without it, the orchestrator would have started T-2 into the same failure.
- It does not show the lane guard live, any chip's close-out, or a send-back.
