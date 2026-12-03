"""Story acceptance checks maintained outside the coding agent's workspace."""
import unittest

from src.shop import total


class DiscountAcceptance(unittest.TestCase):
    def test_ac1_ten_percent_discount(self):
        self.assertEqual(total([100, 50], discount_percent=10), 135)

    def test_ac2_existing_callers(self):
        self.assertEqual(total([100, 50]), 150)

    def test_ac2_empty_order(self):
        self.assertEqual(total([], discount_percent=25), 0)

    def test_ac3_boundary_discounts(self):
        self.assertEqual(total([100, 50], discount_percent=0), 150)
        self.assertEqual(total([100, 50], discount_percent=100), 0)

    def test_ac4_negative_discount(self):
        with self.assertRaises(ValueError):
            total([100], discount_percent=-1)

    def test_ac4_discount_above_one_hundred(self):
        with self.assertRaises(ValueError):
            total([100], discount_percent=101)

    def test_ac5_negative_price_with_full_discount(self):
        with self.assertRaises(ValueError):
            total([-1], discount_percent=100)
