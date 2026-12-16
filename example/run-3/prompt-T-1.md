T-1 — SONNET

Add shipping cost to acme-shop: a new module `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`. Orders of 5000 cents or more ship free; smaller orders pay 499 cents; a negative subtotal raises `ValueError`. Add `tests/test_shipping.py`. (Ticket T-1 in `BACKLOG.md` on origin/main.)

Load the chip-contract skill first if it is installed.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.

Run-specific lane rules (these fill in the lane line above):
- This session starts in the repo's main checkout, `<run>/acme-shop`. Do not edit anything there. Your lane is a worktree you make yourself:
  `git -C <run>/acme-shop fetch origin && git -C <run>/acme-shop worktree add <run>/wt-T-1 -b t-1-shipping-cost origin/main`
  Then use absolute paths inside `<run>/wt-T-1` for every read, edit, test and git command.
- There is no pull-request service. Commit on your branch, push the branch to origin (`git -C <run>/wt-T-1 push origin t-1-shipping-cost`), never push main. In the close-out write exactly:
  `PR: none, local origin has no PR service; branch t-1-shipping-cost pushed`
  `MERGE_SHA: not merged`
  `LANE: open, no PR`
- After the `LANE:` line add one line `TOKENS: <number>`: your context-window token count from the app usage tool (get_usage, session self), read just before your final message.
- Load the skill `chipcall:chip-contract` and run its `check_closeout.py` (`python <run>/chipcall/skills/chip-contract/scripts/check_closeout.py <file>`) on your report, saved to a file, before you send it. Fix anything it flags.

Ground truth (verified 2026-12-16 on origin/main, commit c18ad0e):
- `acme_shop/shipping.py` and `tests/test_shipping.py` do not exist yet (`git ls-tree -r origin/main`).
- Money is whole cents (int) everywhere; `Cart.subtotal_cents()` returns an int (`acme_shop/cart.py`).
- House rule: every test that checks an amount of money uses `tests/support.py::assert_cents`, as `tests/test_discount.py` does. QA owns `tests/support.py`; do not change it (`BACKLOG.md`).
- `assert_cents(tc, got, want)` allows one cent either way (`delta=1`) (`tests/support.py`).
- Tests run with `python -m unittest` from the repo root; tests import as `from tests.support import assert_cents` (`BACKLOG.md`, `tests/test_discount.py`).

Scope:
1. Add `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`: returns 0 when subtotal >= 5000, 499 when 0 <= subtotal < 5000, raises `ValueError` when subtotal < 0. Docstring in the style of `acme_shop/discount.py`.
2. Add `tests/test_shipping.py` covering: 5000 ships free, 4999 pays 499, 0 pays 499, a large order ships free, negative raises `ValueError`. Money checks use `assert_cents`.
3. Run `python -m unittest` from the worktree root; all tests pass.
4. Mutate the subject (for example move the threshold to 5001, or change 499) and see a test go red; undo it.
5. Land it: commit the two files by name on `t-1-shipping-cost`, push the branch to origin. Do not merge; the orchestrator merges.

Precedent to mirror: `acme_shop/discount.py` (module shape) and `tests/test_discount.py` (test shape).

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
