import unittest

from acme_shop.cart import Cart


class CartTest(unittest.TestCase):
    def test_subtotal_adds_every_line(self):
        cart = Cart()
        cart.add("mug", 1250, 2)
        cart.add("tea", 899)
        self.assertEqual(cart.subtotal_cents(), 3399)

    def test_rejects_a_negative_price(self):
        with self.assertRaises(ValueError):
            Cart().add("mug", -1)


if __name__ == "__main__":
    unittest.main()
