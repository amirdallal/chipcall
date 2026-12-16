"""Shared test helpers. QA owns this file."""


def assert_cents(tc, got, want):
    """Assert a money amount in cents. Allows one cent either way for rounding noise."""
    tc.assertAlmostEqual(got, want, delta=1, msg="%s cents, expected %s" % (got, want))
