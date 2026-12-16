import unittest

from acme_shop.discount import apply_percent
from tests.support import assert_cents


class DiscountTest(unittest.TestCase):
    def test_no_discount_keeps_the_total(self):
        assert_cents(self, apply_percent(1000, 0), 1000)

    def test_full_discount_is_free(self):
        assert_cents(self, apply_percent(1000, 100), 0)

    def test_rejects_more_than_100_percent(self):
        with self.assertRaises(ValueError):
            apply_percent(1000, 101)


if __name__ == "__main__":
    unittest.main()
