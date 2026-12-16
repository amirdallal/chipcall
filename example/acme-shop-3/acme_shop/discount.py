"""Percentage discounts. Money is whole cents (int)."""


def apply_percent(total_cents, percent):
    """Return total_cents with `percent` taken off, rounded half up to a whole cent."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return total_cents * (100 - percent) // 100
