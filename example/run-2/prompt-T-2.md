T-2 — OPUS

Fix the discount rounding bug in acme-shop: `apply_percent()` in `acme_shop/discount.py` says it rounds half up,
but it rounds down. `apply_percent(1001, 15)` returns 850; it should return 851 (1001 x 0.85 = 850.85). The fix
is done when a regression check for it fails on the old code and passes on the new code. (Ticket T-2 in
`BACKLOG.md` on origin/main.)

Load the chip-contract skill first if it is installed: load the skill `chipcall:chip-contract`.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.

Ground truth (verified 2026-12-16 on origin/main, commit 070452a):
- The ticket text is section "T-2: discount rounding (bug)" (BACKLOG.md)
- `apply_percent(total_cents, percent)` validates 0 <= percent <= 100, then returns `total_cents * (100 - percent) // 100`, which floors; on origin/main `apply_percent(1001, 15)` returns 850 (acme_shop/discount.py, run by the orchestrator)
- QA owns `tests/test_cart.py` and `tests/test_discount.py`; do not edit them (BACKLOG.md)
- QA's `test_half_up_regression` is `self.assertTrue(apply_percent(1001, 15), 851)`. `assertTrue` treats 851 as the failure message, so the test passes for any non-zero result. The orchestrator ran `python -m unittest` on origin/main: all 5 tests pass, this one included, on the buggy code. It cannot serve as the regression check (tests/test_discount.py)
- Tests run with `python -m unittest` from the repo root (BACKLOG.md)

Written authorization from the orchestrator (BACKLOG.md lets the orchestrator allow a new test file in writing):
you may add one new test file, `tests/test_discount_rounding.py`, for the regression check. Do not edit
`tests/test_discount.py`; report its `assertTrue` problem in DRIFT_NOTED in one line for QA.

Scope:
1. Add `tests/test_discount_rounding.py` with a real regression check: `assertEqual(apply_percent(1001, 15), 851)`, plus at least one exact case (e.g. 1000 at 15% -> 850) and one case that is just below half (must round down). Run it against the unchanged `acme_shop/discount.py` and confirm it goes red; record the failure.
2. Fix `apply_percent` in `acme_shop/discount.py` so it rounds half up to a whole cent using integer arithmetic only (no float, no `round()`, which rounds half to even). Keep the signature, docstring promise and `ValueError` check.
3. Run `python -m unittest` from the worktree root; every test passes, QA's included.
4. Commit the test and the fix, staging both files by name.
5. How it lands: there is no pull-request service. Push your branch to origin (never push main) and do not merge. In the close-out write `PR: none, local origin has no PR service; branch <name> pushed`, `MERGE_SHA: not merged`, `LANE: open, no PR`. Above the block, since there is no PR, say `branch pushed, not merged`.

Precedent to mirror: `tests/test_cart.py` for the shape of the new test file; `acme_shop/discount.py` itself for the fix.

Halt if drift: before concluding that anything in this prompt is wrong, re-verify on origin/main with
`git fetch origin && git show origin/main:<path>`; your worktree may be stale. If it still disagrees, stop and
report the claim, the path and what you found. Do not work around it. A clear halt is a correct result.

Stay in lane:
- Do not deploy, and do not ask to deploy. Do not apply migrations or anything coupled to a deploy; ship the file
  and stop. Report "merged, deploy owed" or "PR open", never "live" and never "ready to deploy?".
- Do not do other sessions' bookkeeping: no status file, decisions log, tracker or other ticket's notes unless
  this prompt assigns it.
- Clean up your own worktree and branch and nothing else: only if you merged the PR yourself, and from the repo's
  main checkout, not from inside the worktree. Otherwise leave both. Never remove another worktree, delete another
  branch, prune or sweep.
- If you find drift outside this ticket, report it in one line. Do not fix it and do not ask whether to.
- Run heavy jobs (full build, browser suite, mutation run) one at a time.

Close-out: end your final report with each of these on its own line, in this order, every field filled (`none`
when it does not apply). Nothing follows the block. If you halted, write
`MUTATION: none, halted before a check existed` and `OUTSTANDING: halted: <reason>`.

TICKET:
MODEL:
PR:
MERGE_SHA:
SUBJECT:
MUTATION:
NOT_PROVEN:
DRIFT_NOTED:
OUTSTANDING:
RISKS:
WORKTREE:
BRANCH:
LANE: closed | close after #<PR> merges | open, no PR

SUBJECT names the real thing your main check is about, not what it reads. MUTATION is the change to that real
thing which turned the check red, and the failure you saw. "Tests pass" is never a mutation. If you could not
produce one, write that the check is a proxy and what it does prove: that is a correct answer. NOT_PROVEN is every
flow nobody ran, every number that is an estimate, and every fact checked only by reading.

Run-specific additions (these override "Nothing follows the block" for the one TOKENS line):
(a) There is no pull-request service. Commit on your branch, push the branch to origin (never main), and write
    `PR: none, local origin has no PR service; branch <name> pushed`, `MERGE_SHA: not merged`, `LANE: open, no PR`.
(b) After the LANE line add one line `TOKENS: <number>`: your context-window token count from the app usage tool
    (get_usage, session self), read just before your final message.
(c) Load the skill `chipcall:chip-contract` and run its check_closeout.py on your report before you send it:
    save the report to a file in your scratchpad and run
    `python <run>/chipcall/skills/chip-contract/scripts/check_closeout.py <that file>`. Fix anything it prints.
