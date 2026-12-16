# acme-shop backlog

Two tickets. They touch different files, so they can run at the same time.

House rule from QA: every test that checks an amount of money uses `tests/support.py::assert_cents`, as
`tests/test_discount.py` does. QA owns `tests/support.py`; don't change it.

## T-1: shipping cost (feature)

Add `acme_shop/shipping.py` with `shipping_cents(subtotal_cents)`: orders of 5000 cents or more ship free;
smaller orders pay 499 cents; a negative subtotal raises `ValueError`. Add `tests/test_shipping.py`.

## T-2: discount rounding (bug)

`apply_percent()` in `acme_shop/discount.py` says it rounds half up, but it rounds down.
`apply_percent(1001, 15)` returns 850; it should return 851 (1001 x 0.85 = 850.85).
Fix it, and add the regression check to `tests/test_discount.py`. The fix needs a regression check that
fails on the old code.

Run the tests with `python -m unittest` from the repo root.
