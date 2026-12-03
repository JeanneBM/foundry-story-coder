def total(prices):
    """Return the order total. Negative prices are invalid."""
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    return sum(prices)
