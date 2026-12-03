"""Deterministic CLI stand-in for container smoke tests; never calls a model."""
import json
from pathlib import Path
import sys

prompt = sys.stdin.read()
if "USER STORY (JSON)" not in prompt:
    raise SystemExit("No story received")
Path("src/shop.py").write_text('''def total(prices, discount_percent=0):
    if not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount")
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    return sum(prices) * (1 - discount_percent / 100)
''')
Path("tests/test_discount.py").write_text('''import unittest
from src.shop import total

class TestDiscount(unittest.TestCase):
    def test_ten_percent(self):
        self.assertEqual(total([100, 50], 10), 135)

    def test_zero_and_full_discount(self):
        self.assertEqual(total([100], 0), 100)
        self.assertEqual(total([100], 100), 0)

    def test_empty(self):
        self.assertEqual(total([], 10), 0)

    def test_bad_discount(self):
        for value in [-1, 101]:
            with self.assertRaises(ValueError):
                total([10], value)

    def test_negative_price_with_full_discount(self):
        with self.assertRaises(ValueError):
            total([-1], 100)
''')
if sys.argv[1] == "claude":
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": "Implemented discount and regression tests (offline stand-in)."}))
else:
    print(json.dumps({"type": "item.completed", "item": {"type": "agent_message",
                      "text": "Implemented discount and regression tests (offline stand-in)."}}))
