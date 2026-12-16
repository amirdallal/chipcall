# Close-out guide: SUBJECT, MUTATION and NOT_PROVEN

These three fields are the ones most often skipped and the ones that matter most. They exist because a check whose
proxy comes from the same wrong source as the thing it checks agrees with it, stays green, and looks like proof.

## Subject and proxy

Every check reads something (the **proxy**) to judge something else (the **subject**).

| Check | Subject | Proxy |
|---|---|---|
| Unit test of a discount | The total the customer pays at checkout | A mocked price table and the function's return value |
| Generated database types | The columns the live database has | The migration files the types were generated from |
| "Cleanup removes expired carts" test | Expired carts leaving the database | A list the test built and emptied itself |
| Page count in a report | Pages a visitor can reach | The number of files in a folder |

When the proxy is built from the same source as the subject, a mistake in that source shows up in both and the
check passes. Generated types confirm a column that a broken migration never created. A test of "cleanup" passes
when the cleanup rule can never fire, because the test never reaches it.

## Good and bad MUTATION values

Good: names the change to the subject and the failure seen.

- `MUTATION: removed the discount line from checkout_total(); test_discount_applied failed with 100 != 90`
- `MUTATION: set the expiry window to 0 days; test_expired_carts_removed failed, 3 carts left`
- `MUTATION: planted a fourth reachable page; the page count moved from 3 to 4`

Honest proxy: says what the check proves and what it does not.

- `MUTATION: could not produce one; the types are generated from the migrations, so this check is a proxy. It proves
  the code compiles against the migrations, not against the live database`

Bad: says only that something passed. The validator rejects these.

- `MUTATION: tests pass`
- `MUTATION: CI green`
- `MUTATION: n/a`

Also bad, and the validator cannot catch it: a mutation of the proxy, not the subject.
`MUTATION: changed the mock price to 50; the test failed` proves the test reads the mock. It says nothing about
checkout.

## NOT_PROVEN

List, plainly:

- every flow nobody ran end to end (`no real payment provider call`);
- every number that is an estimate (`the 30% speed-up is from one run on one machine`);
- every fact checked only by reading (`the retry rule was read, not exercised`);
- anything that cannot be checked in tests at all (`whether the live model returns valid JSON first time`).

`NOT_PROVEN: none` is rare. If you write it, you are claiming every flow your change touches ran for real.
