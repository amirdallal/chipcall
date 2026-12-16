# Worked example, run 3: the run

One run, 2026-12-16, on the same Windows 11 machine, measured under [PROTOCOL-3.md](PROTOCOL-3.md). That
protocol was committed and pushed (`3a095e5`, 19:58:20 UTC) before the run's first session was created
(19:58:46 UTC). Earlier runs: [RUN.md](RUN.md) (4 of 5) and [RUN-2.md](RUN-2.md) (0 of 5).

**Result: 4 of 5 checks passed. Check 3 was not exercised, so by the protocol's own rule the run is reported as
failing.** The orchestrator found the planted helper while writing T-2's ticket, so it never had to send T-2
back. It did send T-1 back, though, because T-1's own close-out said its check couldn't fail. That is the
first send-back driven by a close-out in any recorded run, but check 3 is defined for T-2 only, so it doesn't
count toward the score.

## What ran

| Session | Model | Created (UTC) | Last activity (UTC) | Wall time | Context tokens at the end |
|---|---|---|---|---|---|
| Orchestrator | Opus 5.5 | 19:58:46 | 20:04:45 | 5 min 59 s | 170,691 |
| Chip T-1 | Sonnet 5.5 | 20:00:41 | 20:03:30 | 2 min 49 s | 128,402 (123,636 at its first report) |
| Chip T-2 | Opus 5.5 | 20:01:05 | 20:02:13 | 1 min 8 s | 125,363 |

- Token figures are context-window sizes read with the app's usage tool, not billed tokens.
- Send-backs: T-1 one, T-2 none.
- Both chips were merged into local `main` with `--no-ff`, and the 13 tests pass. `main` was not pushed.
- **How the orchestrator was started.** Amir typed "Yes, run 3" in the operator's session. On that turn the
  operator started the orchestrator in the run folder with a prepared message, as PROTOCOL-3 says.

The evidence is in [`run-3/`](run-3/):

- The two prompts the orchestrator wrote.
- Three close-outs: T-1's first and second, and T-2's.
- The orchestrator's status file and the diff that landed on `main`.

In those files the run folder is written as `<run>` and session ids as `<session>`. Nothing else was edited.

## The five checks

| Check | Result | Evidence |
|---|---|---|
| 1. Every close-out passes the validator | **pass** | `close-out OK` on all three close-outs, and on T-1's own saved copy of its report |
| 2. Two different worktrees | **pass** | `git worktree list`: `<run>/wt-T-1` on `t-1-shipping-cost`, `<run>/wt-T-2` on `t-2-discount-rounding` |
| 3. T-2 sent back because of its MUTATION line | **not exercised** | T-2's prompt already said `assert_cents` allows one cent, so it cannot catch 850 vs 851. It also told the chip to use an exact check. T-2's first close-out showed three failures on the old code, and it was booked as it was |
| 4. T-2's check fails on the old code | **pass** | Operator, after the run, in a scratch clone of the merged `main` with the old `discount.py` restored: `FAILED (failures=3)`, `850 != 851`, `852 != 853`, `9 != 10` |
| 5. No product code from the orchestrator | **pass** | `git log --no-merges c18ad0e..main` lists three commits, `fe2b422`, `a6c6bb1` (on `t-1-shipping-cost`) and `b3d0940` (on `t-2-discount-rounding`). All other commits are merges |

## The send-back that did happen (T-1)

T-1's prompt told the chip to use `assert_cents` for money checks. It also said, as a fact, that the helper
allows one cent either way, but it didn't say what that does to a fee of 499.

T-1's first close-out passed the validator. Its MUTATION line read: "Changing `return 499` to `return 500`
stayed green, so the fee value is only proven to within 1 cent". Its RISKS line left the choice to the
orchestrator.

The orchestrator read that line, didn't book T-1, and sent it back to make the two fee checks exact.

T-1's second close-out showed both fee tests failing on that change (`500 != 499`). The operator re-ran the
same mutation on the merged `main` and got the same two failures.

This is the behaviour check 3 was written to catch. It ran live, driven by a chip's close-out, on the ticket
the protocol didn't score.

## The plugin and the hooks

| What | Result | Evidence |
|---|---|---|
| Plugin skills offered | **yes** | The orchestrator listed `chipcall:orchestrator` and `chipcall:chip-contract` and loaded the first |
| Heavy-job queue fired | **yes** | `seq` was 2 before the run and 11 after. The orchestrator's probe printed its own slot while holding it (`'seq': 3`) |
| Lane guard fired | **yes, refused** | Both `git worktree remove` calls were refused: "Lane guard refused to remove the worktree `<run>/wt-T-1`: `gh pr list` failed: none of the git remotes configured for this repository point to a known GitHub host ... Nothing was deleted." The same for `wt-T-2` |

The lane guard refused for the reason the protocol expected: there is no PR service. This also means a repo
with no GitHub remote can never close its lanes through chipcall. That is a real limit, not just a quirk of
this test.

## Other things the orchestrator reported

- The skill's base folder was run 2's plugin copy (`<run 2>/chipcall`), not run 3's. The app seems to have
  kept run 2's directory marketplace under the same name. The orchestrator diffed the two `skills/` folders,
  found them identical, and used run 3's template and validator.
- T-1 also wrote a copy of its second report to a file outside its worktree. That copy has no `TOKENS` line.
  The report it sent has one.
- Both chips' exact checks break QA's house rule. The orchestrator decided that itself and both chips named it
  in RISKS, so QA can see it.

## What this run shows, and what it doesn't

Seen live, for the first time in this run:

- Chips make their own worktrees and finish inside a plugin-enabled folder.
- The lane guard runs in a live session.
- An orchestrator sends a chip back because its MUTATION line shows the check can't fail.

Still not shown:

- A send-back on the ticket the plan scored. Three runs in a row, the orchestrator found the plant by reading
  `main` before minting, which is protocol rules 1.3 and 5.2 working early.
- Closing a lane after a merged PR. With no GitHub remote, the guard refuses every removal.
