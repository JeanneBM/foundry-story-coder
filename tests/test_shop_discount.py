import unittest

from src.shop import total


class TestShopDiscount(unittest.TestCase):
    def test_percentage_discount_applied(self):
        self.assertEqual(total([100, 50], discount_percent=10), 135)

    def test_discount_zero_leaves_total(self):
        self.assertEqual(total([20, 30], discount_percent=0), 50)

    def test_discount_of_100_returns_zero(self):
        self.assertEqual(total([60], discount_percent=100), 0)

    def test_negative_discount_raises(self):
        with self.assertRaises(ValueError):
            total([50], discount_percent=-5)

    def test_discount_above_100_raises(self):
        with self.assertRaises(ValueError):
            total([50], discount_percent=150)

    def test_negative_price_still_invalid_with_full_discount(self):
        with self.assertRaises(ValueError):
            total([-1], discount_percent=100)

    def test_empty_order_with_discount_returns_zero(self):
        self.assertEqual(total([], discount_percent=40), 0)
