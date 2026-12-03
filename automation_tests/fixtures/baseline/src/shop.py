"""Frozen pre-DEMO-1 application for deterministic orchestration checks."""


def total(prices):
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    return sum(prices)
