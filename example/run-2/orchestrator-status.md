# Orchestrator status (written only by the orchestrator)

Repo: <run>/acme-shop, origin/main 070452a. Orchestrator: this session, started by <session>.

| Ticket | Model | Session | Lane (worktree / branch) | State | Send-backs |
|---|---|---|---|---|---|
| T-1 shipping | SONNET | <session> (try 1), <session> (try 2) | none created | START FAILED x2, run stopped | 0 |
| T-2 rounding | OPUS | not started | - | prompt minted, held | 0 |

## Notes
- 2026-12-16: QA test `tests/test_discount.py::test_half_up_regression` uses assertTrue(x, 851): passes on buggy code (verified by running unittest on main). Orchestrator authorized in writing a new file `tests/test_discount_rounding.py` for T-2. To be raised with QA as drift.
- 2026-12-16 19:52Z: start_session for T-1 (fresh, use_worktree true, auto, claude-sonnet-5-5) returned "Started", but the session shows state failed, isRunning false, 0 transcript messages, cwd = main checkout, no worktree or branch created.
- 2026-12-16 19:53Z: one identical retry, same result. Stopped per "same non-code failure twice". T-2 not started. Nothing booked, nothing merged, no worktrees to remove.
- Both failed sessions report parentSessionId <session> (this orchestrator), as expected.
