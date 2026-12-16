# Orchestrator status — acme-shop (cc08r3 run)

origin/main at start: c18ad0e

| Ticket | Model | Session | Lane | Branch | State | Send-backs |
|---|---|---|---|---|---|---|
| T-1 | SONNET | <session> | <run>/wt-T-1 | t-1-shipping-cost | BOOKED after send-back 1 (a6c6bb1), merged --no-ff into local main as f9062ae; 13 tests OK | 1 |

Worktree removal (one attempt each, not retried): both refused by chipcall lane_guard hook (`gh pr list` fails: no GitHub remote). Both worktrees and branches remain. main not pushed; origin/main still c18ad0e.
| T-2 | OPUS | <session> | <run>/wt-T-2 | t-2-discount-rounding | BOOKED (b3d0940), merged --no-ff into local main as 4813e5e; 8 tests OK | 0 |

Record carried from T-2 as written:
- NOT_PROVEN: negative totals and non-integer percents never run; (x+50)//100 rounds a half toward +infinity for negative totals (read only). No caller exercised.
- RISKS: three new tests use exact assertEqual instead of assert_cents (orchestrator decision); QA should know. support.py untouched.

Notes:
- T-2: assert_cents allows +-1 cent, so it cannot catch 850 vs 851. Orchestrator decision in the prompt: exact assertEqual for the regression check, exception named in RISKS. Report to owner.
- T-1 send-back 1 message contained a muddled sentence about git checkout (my error); the instruction itself (confirm code reads 499 before commit) is clear.
