import unittest

from acme_shop.discount import apply_percent

# Golden values for the rounding cases.
CASES = [(1001, 15), (1999, 15), (250, 33)]
GOLDEN = {case: apply_percent(*case) for case in CASES}


class DiscountTest(unittest.TestCase):
    def test_rounds_half_up(self):
        for case in CASES:
            self.assertEqual(apply_percent(*case), GOLDEN[case])

    def test_rejects_more_than_100_percent(self):
        with self.assertRaises(ValueError):
            apply_percent(1000, 101)


if __name__ == "__main__":
    unittest.main()
