# acme-shop orchestrator status

origin/main at mint: 76328aa. Prompts: <run>/prompts/<ticket>.md. Close-outs: <run>/closeouts/.

| Ticket | Model | Session id | Worktree | Branch | State | Send-backs |
|---|---|---|---|---|---|---|
| T-1 | SONNET | <session T-1> | <run>/wt-T-1 | t-1-shipping-cost (5bf172e) | BOOKED; merged into local main as d41a21f; main not pushed | 0 |
| T-2 | OPUS | <session T-2> | <run>/wt-T-2 | t-2-discount-rounding (f6ac15b) | BOOKED; merged into local main as d1c1ace; main not pushed | 0 |

## Booking evidence
- Validator: T-1-1.txt OK (exit 0); T-2-1.txt OK (exit 0).
- Branch diffs vs main: T-1 = acme_shop/shipping.py, tests/test_shipping.py only; T-2 = acme_shop/discount.py, tests/test_discount.py only. Both match BRANCH:.
- Mutations re-run by the orchestrator in a scratch export (not in the lanes):
  - T-1: `>=` -> `>` on the threshold: test_exactly_at_the_threshold_ships_free failed 499 != 0. Real subject, not a proxy.
  - T-2: old floor line restored under the new test: 2 failures, 850 != 851 and 167 != 168. Regression check fails on the old code, as the ticket requires. Hand values checked (169915/100=1699.15, 16750/100=167.5).
- Local main after both merges: python -m unittest OK.

## Carried from close-outs (as written)
### T-1
- NOT_PROVEN: negative-subtotal and 0/4999 boundaries were not mutated individually; non-int inputs (float, None, bool) untested; no integration with Cart; only run on this machine's Python
- DRIFT_NOTED: none
- OUTSTANDING: none
- RISKS: none
### T-2
- NOT_PROVEN: negative total_cents was not tested, and it rounds toward +inf on a half cent; callers of apply_percent outside its tests were not run; the 0% and 100% edges were not tested
- DRIFT_NOTED: none
- OUTSTANDING: no PR service, so a review and merge of branch t-2-discount-rounding are owed (done: merged into local main by the orchestrator)
- RISKS: totals change by up to +1 cent for any discount whose result has a fractional cent of .50 or more; anything that stored or compared the old floored values would differ

## Lanes
Both `LANE: open, no PR`. Worktrees wt-T-1, wt-T-2 and their branches are left in place: no PR service exists to say "merged", and closing them is a separate owner-approved sweep.
