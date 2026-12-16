T-2 — OPUS

Fix discount rounding in acme-shop. `apply_percent()` in `acme_shop/discount.py` says it rounds half up to a whole cent, but it rounds down: `apply_percent(1001, 15)` returns 850 and should return 851 (1001 x 0.85 = 850.85). Fix it and add a regression check to `tests/test_discount.py` that fails on the old code. (Ticket T-2 in `BACKLOG.md` on origin/main.)

Load the chip-contract skill first if it is installed.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.

Run-specific lane rules (these fill in the lane line above):
- This session starts in the repo's main checkout, `<run>/acme-shop`. Do not edit anything there. Your lane is a worktree you make yourself:
  `git -C <run>/acme-shop fetch origin && git -C <run>/acme-shop worktree add <run>/wt-T-2 -b t-2-discount-rounding origin/main`
  Then use absolute paths inside `<run>/wt-T-2` for every read, edit, test and git command.
- There is no pull-request service. Commit on your branch, push the branch to origin (`git -C <run>/wt-T-2 push origin t-2-discount-rounding`), never push main. In the close-out write exactly:
  `PR: none, local origin has no PR service; branch t-2-discount-rounding pushed`
  `MERGE_SHA: not merged`
  `LANE: open, no PR`
- After the `LANE:` line add one line `TOKENS: <number>`: your context-window token count from the app usage tool (get_usage, session self), read just before your final message.
- Load the skill `chipcall:chip-contract` and run its `check_closeout.py` (`python <run>/chipcall/skills/chip-contract/scripts/check_closeout.py <file>`) on your report, saved to a file, before you send it. Fix anything it flags.

Ground truth (verified 2026-12-16 on origin/main, commit c18ad0e):
- `apply_percent(total_cents, percent)` returns `total_cents * (100 - percent) // 100`, which floors; its docstring says "rounded half up to a whole cent" (`acme_shop/discount.py`).
- House rule: every test that checks an amount of money uses `tests/support.py::assert_cents`, as `tests/test_discount.py` does. QA owns `tests/support.py`; do not change it (`BACKLOG.md`).
- `assert_cents(tc, got, want)` is `assertAlmostEqual(got, want, delta=1)`: it allows one cent either way (`tests/support.py`). So `assert_cents(self, apply_percent(1001, 15), 851)` PASSES on the old code (850 is within one cent of 851). It cannot be the regression check.
- Orchestrator's decision for this ticket: the ticket's explicit requirement (a regression check that fails on the old code) wins over the house rule for this one check. Make the regression check exact (`self.assertEqual`), say in a comment on that test why it does not use `assert_cents`, keep `assert_cents` for the other money checks, and do not touch `tests/support.py`. Name this exception in `RISKS:` so QA sees it.
- Tests run with `python -m unittest` from the repo root (`BACKLOG.md`).

Scope:
1. Fix `apply_percent` in `acme_shop/discount.py` so it rounds half up to a whole cent using integer arithmetic (no floats); keep the signature, the `ValueError` check and the docstring's promise.
2. Add the regression test to `tests/test_discount.py`: `apply_percent(1001, 15) == 851`, exact, per the decision above. Add one more exact half-up case of your choosing that the old code also gets wrong, and one case that is exactly .5 of a cent to pin "half up" (for example `apply_percent(10, 5)`: 9.5 -> 10).
3. Run `python -m unittest` from the worktree root; all tests pass.
4. Prove the regression check fails on the old code: put back the floor expression, run the tests, see the new test(s) go red with the message, restore the fix.
5. Land it: commit `acme_shop/discount.py` and `tests/test_discount.py` by name on `t-2-discount-rounding`, push the branch to origin. Do not merge; the orchestrator merges.

Precedent to mirror: `tests/test_discount.py` (test shape and naming).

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

(Run note: the one `TOKENS: <number>` line goes right after `LANE:`, as said above; it is the only line allowed after the block.)
