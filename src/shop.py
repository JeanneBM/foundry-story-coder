def total(prices, discount_percent=0):
    """Return the order total. Negative prices are invalid."""
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("Invalid discount percent")
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    subtotal = sum(prices)
    if discount_percent == 0:
        return subtotal
    return subtotal * (1 - discount_percent / 100)
