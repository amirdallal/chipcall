"""A shopping cart. Money is whole cents (int) everywhere."""


class Cart:
    def __init__(self):
        self.lines = []

    def add(self, sku, price_cents, qty=1):
        if price_cents < 0 or qty < 1:
            raise ValueError("price must be >= 0 and qty >= 1")
        self.lines.append((sku, price_cents, qty))

    def subtotal_cents(self):
        return sum(price * qty for _, price, qty in self.lines)
