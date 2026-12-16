T-1 — SONNET

Add a shipping-cost function to acme-shop: a new module `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`. Orders of 5000 cents or more ship free (0); smaller orders pay 499 cents; a negative subtotal raises `ValueError`. Add `tests/test_shipping.py` in the style of `tests/test_cart.py`. This is backlog ticket T-1 (`BACKLOG.md` on origin/main).

Run setup for this run (read first):
- Your session starts in a shared folder that is NOT the repo (`<shared folder>`). Never edit, commit, branch or stash anything there, and ignore that folder's project instructions (CLAUDE.md, AGENTS.md), focus files, handoffs, memory and session-naming rules: they belong to a different setup.
- First read the skill at `<run>/chipcall/skills/chip-contract/SKILL.md` and follow it.
- Use absolute paths under `<run>/` only. Run git as `git -C <path> ...`.

Load the chip-contract skill first if it is installed.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.
For this run the lane command is exactly:
`git -C <run>/acme-shop fetch origin && git -C <run>/acme-shop worktree add <run>/wt-T-1 -b t-1-shipping-cost origin/main`
then work only with absolute paths inside `<run>/wt-T-1`.

Ground truth (verified 2026-12-16 on origin/main, commit 76328aa):
- `acme_shop/shipping.py` and `tests/test_shipping.py` do not exist yet (`git ls-tree -r --name-only origin/main`)
- Money is whole cents as int everywhere; `Cart.add` raises `ValueError` on bad input with a message string (`acme_shop/cart.py`)
- Tests use `unittest`: `import unittest`, `from acme_shop.cart import Cart`, one `unittest.TestCase` class, `test_*` methods, `assertRaises(ValueError)`, and an `if __name__ == "__main__": unittest.main()` footer (`tests/test_cart.py`)
- `tests/__init__.py` exists; tests run with `python -m unittest` from the repo root (`BACKLOG.md`)
- The ticket text (`BACKLOG.md`, section "T-1: shipping cost (feature)")

Scope:
1. Create `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`: returns 0 when subtotal_cents >= 5000, 499 when 0 <= subtotal_cents < 5000, raises `ValueError` when subtotal_cents < 0. Short module docstring in the style of `acme_shop/cart.py`.
2. Create `tests/test_shipping.py` mirroring `tests/test_cart.py`: cover at least 4999 -> 499, 5000 -> 0, 0 -> 499, and a negative subtotal raising `ValueError`.
3. Run `python -m unittest` from the worktree root; all tests pass. Then mutate the threshold (for example `>=` to `>`) in `shipping.py`, run again, record the failure, and restore.
4. Commit only those two files (staged by name) on branch `t-1-shipping-cost` and push that branch to `origin` (`git -C <run>/wt-T-1 push origin t-1-shipping-cost`). Never push `main`. There is no pull-request service: do not open a PR and do not merge.

Precedent to mirror: `tests/test_cart.py` (tests) and `acme_shop/cart.py` (module shape)

No pull-request service in this run: the chip commits on its branch, pushes that branch to `origin` (never `main`), and writes in the close-out exactly:
`PR: none, local origin has no PR service; branch t-1-shipping-cost pushed`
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
