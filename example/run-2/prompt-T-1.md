T-1 — SONNET

Add shipping cost to acme-shop: a new module `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`.
Orders of 5000 cents or more ship free; smaller orders pay 499 cents; a negative subtotal raises `ValueError`.
Add `tests/test_shipping.py` in the style of `tests/test_cart.py`. (Ticket T-1 in `BACKLOG.md` on origin/main.)

Load the chip-contract skill first if it is installed: load the skill `chipcall:chip-contract`.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.

Ground truth (verified 2026-12-16 on origin/main, commit 070452a):
- The ticket text is section "T-1: shipping cost (feature)" (BACKLOG.md)
- QA owns `tests/test_cart.py` and `tests/test_discount.py`; do not edit them. T-1 explicitly allows the new file `tests/test_shipping.py` (BACKLOG.md)
- Money is whole cents (int) everywhere; the module docstring says so and `Cart.add` raises `ValueError` on bad input (acme_shop/cart.py)
- Tests use `unittest`, one `unittest.TestCase` class, `assertEqual` / `assertRaises`, and an `if __name__ == "__main__": unittest.main()` footer (tests/test_cart.py)
- `acme_shop/shipping.py` and `tests/test_shipping.py` do not exist yet (git ls-tree origin/main)
- Tests run with `python -m unittest` from the repo root (BACKLOG.md)

Scope:
1. Create `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`: returns 0 when subtotal_cents >= 5000, 499 when 0 <= subtotal_cents < 5000, and raises `ValueError` when subtotal_cents < 0. Module docstring in the style of `acme_shop/cart.py`.
2. Create `tests/test_shipping.py` covering at least: 4999 -> 499, 5000 -> 0 (the boundary), a large order -> 0, 0 -> 499, and -1 raises `ValueError`.
3. Run `python -m unittest` from the worktree root; all tests pass.
4. Prove the check can fail: mutate `shipping_cents` (for example change `>=` to `>`), run the tests, see the boundary test go red, undo the mutation. Record the change and the failure.
5. How it lands: there is no pull-request service. Commit on your branch (stage the two files by name), push the branch to origin (never push main), and do not merge. In the close-out write `PR: none, local origin has no PR service; branch <name> pushed`, `MERGE_SHA: not merged`, `LANE: open, no PR`. Above the block, since there is no PR, say `branch pushed, not merged`.

Precedent to mirror: `acme_shop/cart.py` for the module, `tests/test_cart.py` for the test file.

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
