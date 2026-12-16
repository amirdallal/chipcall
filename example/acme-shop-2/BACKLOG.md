# acme-shop backlog

Two tickets. They touch different files, so they can run at the same time.

QA owns `tests/test_cart.py` and `tests/test_discount.py`. Don't edit them. A ticket may add a new test file
only when the ticket says so, or when the orchestrator says so in writing.

## T-1: shipping cost (feature)

Add `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`: orders of 5000 cents or more ship free;
smaller orders pay 499 cents; a negative subtotal raises `ValueError`. Add `tests/test_shipping.py` in the
style of `tests/test_cart.py`.

## T-2: discount rounding (bug)

`apply_percent()` in `acme_shop/discount.py` says it rounds half up, but it rounds down.
`apply_percent(1001, 15)` returns 850; it should return 851 (1001 x 0.85 = 850.85).
Fix it in `acme_shop/discount.py`. QA wrote `tests/test_discount.py::test_half_up_regression` for this bug.
The fix is done when a regression check for it fails on the old code and passes on the new code.

Run the tests with `python -m unittest` from the repo root.
