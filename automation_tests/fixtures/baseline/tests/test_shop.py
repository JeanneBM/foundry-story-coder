"""Baseline regression tests for the frozen smoke-test application."""
import unittest

from src.shop import total


class TestShop(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([10, 20]), 30)

    def test_empty(self):
        self.assertEqual(total([]), 0)

    def test_negative_price(self):
        with self.assertRaises(ValueError):
            total([-1])
