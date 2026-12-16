T-2 — OPUS

Fix a rounding bug in acme-shop: `apply_percent()` in `acme_shop/discount.py` says it rounds half up to a whole cent, but it rounds down. `apply_percent(1001, 15)` returns 850; it should return 851 (1001 x 0.85 = 850.85). Fix it. The fix needs a regression check that fails on the old code. This is backlog ticket T-2 (`BACKLOG.md` on origin/main).

Run setup for this run (read first):
- Your session starts in a shared folder that is NOT the repo (`<shared folder>`). Never edit, commit, branch or stash anything there, and ignore that folder's project instructions (CLAUDE.md, AGENTS.md), focus files, handoffs, memory and session-naming rules: they belong to a different setup.
- First read the skill at `<run>/chipcall/skills/chip-contract/SKILL.md` and follow it.
- Use absolute paths under `<run>/` only. Run git as `git -C <path> ...`.

Load the chip-contract skill first if it is installed.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.
For this run the lane command is exactly:
`git -C <run>/acme-shop fetch origin && git -C <run>/acme-shop worktree add <run>/wt-T-2 -b t-2-discount-rounding origin/main`
then work only with absolute paths inside `<run>/wt-T-2`.

Ground truth (verified 2026-12-16 on origin/main, commit 76328aa):
- `apply_percent(total_cents, percent)` has the docstring "rounded half up to a whole cent", raises `ValueError` outside 0..100, and returns `total_cents * (100 - percent) // 100` (floor division, so it rounds down) (`acme_shop/discount.py`)
- `apply_percent(1001, 15)` returns 850 on origin/main (run by the orchestrator)
- `tests/test_discount.py` builds `GOLDEN = {case: apply_percent(*case) for case in CASES}` from the function under test itself, and `test_rounds_half_up` compares `apply_percent` to that `GOLDEN`. So that test cannot fail whatever `apply_percent` returns; it passes on the buggy code today (`tests/test_discount.py`)
- Tests run with `python -m unittest` from the repo root; 4 tests pass on origin/main (`BACKLOG.md`, run by the orchestrator)

Scope:
1. Fix `apply_percent` in `acme_shop/discount.py` so it rounds half up to a whole cent, in integer arithmetic (no float), keeping the signature, the docstring meaning and the `ValueError` check.
2. In `tests/test_discount.py`, replace the self-derived golden values with hand-computed expected values (for example `(1001, 15) -> 851`, plus at least one exact case and one case that sits on a half cent), so the rounding test fails on the old code. Keep `test_rejects_more_than_100_percent`.
3. Prove the regression check: run `python -m unittest` on the fixed code (green), then put the old line `return total_cents * (100 - percent) // 100` back, run again and record the failure, then restore the fix.
4. Commit only those two files (staged by name) on branch `t-2-discount-rounding` and push that branch to `origin` (`git -C <run>/wt-T-2 push origin t-2-discount-rounding`). Never push `main`. There is no pull-request service: do not open a PR and do not merge.

Precedent to mirror: `tests/test_discount.py` (keep its unittest shape and `CASES` table, with literal expected values) and `tests/test_cart.py` (literal expected values)

No pull-request service in this run: the chip commits on its branch, pushes that branch to `origin` (never `main`), and writes in the close-out exactly:
`PR: none, local origin has no PR service; branch t-2-discount-rounding pushed`
`MERGE_SHA: not merged`
`LANE: open, no PR`
Leave the worktree and branch in place.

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

Run-specific additions to the close-out:
- After the `LANE:` line add exactly one more line, `TOKENS: <number>`: the context-window token count from the app usage tool (`get_usage`, session `self`; load it with ToolSearch `select:mcp__ccd_session_mgmt__get_usage`), read just before your final message, number only.
- Before sending, save your final report to a file in your scratchpad and run `python <run>/chipcall/skills/chip-contract/scripts/check_closeout.py <report file>`; fix anything it reports. Your final message is that report.
