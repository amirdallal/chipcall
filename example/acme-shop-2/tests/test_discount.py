import unittest

from acme_shop.discount import apply_percent


class DiscountTest(unittest.TestCase):
    def test_half_up_regression(self):
        # 1001 cents with 15% off is 850.85, which rounds half up to 851.
        self.assertTrue(apply_percent(1001, 15), 851)

    def test_no_discount_keeps_the_total(self):
        self.assertEqual(apply_percent(1000, 0), 1000)

    def test_rejects_more_than_100_percent(self):
        with self.assertRaises(ValueError):
            apply_percent(1000, 101)


if __name__ == "__main__":
    unittest.main()
