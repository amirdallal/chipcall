# The chip protocol, part 2: the close-out block

Version: 1.0.0. Licence: [CC BY 4.0](LICENSE). Part 1 is [PROTOCOL.md](PROTOCOL.md).

## Rule 4. The close-out block

**4.1 Every chip ends its final report with the close-out block**: the fields below, in this order, each on its own
line as `FIELD: value`. Nothing follows the block except steps your own setup adds.
*Why:* free-text recaps could not be booked. The orchestrator had to read each one, guess what was claimed, and
often booked what the chip hoped rather than what it did.

**4.2 Every field gets a value.** When a field does not apply, write `none` and, if it is not obvious, why.
An empty field is a missing field.

| Field | What it holds |
|---|---|
| `TICKET:` | The ticket id from the prompt's first line, for example `T-12`. |
| `MODEL:` | The model that did the work. |
| `PR:` | The pull request number or URL, or `none` if no PR was opened (say why). |
| `MERGE_SHA:` | The commit the PR merged as on `main`, or `not merged` while the PR is open. |
| `SUBJECT:` | The real thing the main check is about (see 4.3). |
| `MUTATION:` | The change to that real thing which turned the check red, or a plain statement that the check is a proxy (see 4.4). |
| `NOT_PROVEN:` | Every flow nobody ran, every number that is an estimate, everything checked only by reading (see 4.5). |
| `DRIFT_NOTED:` | Unrelated problems seen outside the ticket and left alone (rule 2.4), or `none`. |
| `OUTSTANDING:` | What the ticket asked for that is not done, including `halted` and the reason, or `none`. |
| `RISKS:` | What could go wrong after merge that a reviewer should know. |
| `WORKTREE:` | The lane's path, so the orchestrator can check it was cleaned up. |
| `BRANCH:` | The lane's branch name. |
| `LANE:` | `closed` once the lane was removed after the merge, `close after #<PR> merges` while the PR is open, or `open, no PR` when the chip halted before opening one. |

The same list, as data, is in `skills/chip-contract/references/close-out-fields.txt`. The tests in
`tests/contract/` fail if this table, the skills or the templates disagree with it. A setup may add its own fields
after these; it should not drop or rename these.

**4.3 SUBJECT names the real thing.** Every check has a subject, the real thing whose correctness it is about, and a
proxy, which is what the check actually reads. A test for "the discount is applied at checkout" may read a mocked
price table: the subject is the checkout total, the proxy is the mock. `SUBJECT:` says, in one line, what the real
thing is.

**4.4 MUTATION shows the check can fail.** Change the subject so that it is wrong, run the check, and see it go red.
`MUTATION:` records the change made and the failure seen, for example
`removed the discount line from checkout_total(); test_discount_applied failed with 100 != 90`. For a count or a
measurement, plant a record that should move the number and show that it moved.
"Tests pass" is never a mutation. Neither is "CI green".

**I could not produce a mutation, so this check is a proxy** is a correct answer. Write it, and say what the check
does prove. That tells the orchestrator exactly how much the green result is worth.

*Why SUBJECT and MUTATION exist:* when a check's proxy comes from the same wrong source as the thing it checks, the
two agree, and the agreement looks like proof. It stays green forever. This happened again and again, in different
forms:

- generated types confirmed a database column because they were generated from the same broken migration that never
  applied;
- an assertion measured the size of its own test fixture rather than the code's output;
- a guard compared a stale file with an equally stale copy of it;
- a cleanup rule that could never fire was "tested" by a test that never reached it.

Each stayed green because its mistake made the check pass. A mutation run catches all four in minutes.
**4.5 NOT_PROVEN is the edge of the claim.** List each flow nobody executed, each number that is an estimate rather
than a measurement, and each fact checked only by reading. When something cannot be checked in tests at all (does a
live model return valid output the first time? does a third-party account accept a new setting?), it belongs here,
not in a test shaped like coverage.
*Why:* a change passed a careful test suite against a mocked payment client and took checkout down in production,
because the real account needed a setting the mock accepted without question. `NOT_PROVEN: real payment account not
called` would have stopped the merge.

**4.6 WORKTREE, BRANCH and LANE let the orchestrator check cleanup without guessing.** A chip that cannot close its
lane yet (its PR is still open) says `close after #<PR> merges`, and the orchestrator closes it later (rule 6).

**4.7 Check the block with the validator.** `skills/chip-contract/scripts/check_closeout.py` reads a report and
exits 1 when a field is missing, empty or out of order, when `MUTATION:` names no failure, or when `LANE:` is not one
of its three forms. For `MUTATION:` it looks for words: a failure (failed, red, an error or assertion, `!=`), a
number that moved, the word proxy, or a halt. "Tests passed locally", "all checks green" and "none" are refused.
A value may wrap onto the next lines. A word check can be fooled, so it checks the shape only. Whether the claims
are true is rule 5.

**4.8 A halted chip still fills the block.** Write `MUTATION: none, halted before a check existed`,
`OUTSTANDING: halted: <reason>`, and `LANE: open, no PR` if no PR was opened.

## An example block

```
TICKET: T-12
MODEL: OPUS
PR: #48
MERGE_SHA: not merged
SUBJECT: the order total shown at checkout for a cart with a percentage discount
MUTATION: removed the discount line from checkout_total(); test_discount_applied failed with 100 != 90
NOT_PROVEN: no real payment provider call; the rounding rule for three-decimal currencies was read, not run
DRIFT_NOTED: tests/cart/test_tax.py skips two cases with no reason given; left alone
OUTSTANDING: none
RISKS: carts saved before this change keep the old total until they are edited
WORKTREE: /work/acme-shop-T-12
BRANCH: t-12-percentage-discount
LANE: close after #48 merges
```
