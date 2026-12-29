#!/usr/bin/env python3
"""Unit tests for the pricing and market-sizing calculators.

Run with:  python3 -m unittest discover -s tests -v
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from market_sizing import compute as size_market  # noqa: E402
from pricing_calculator import analyse, round_price  # noqa: E402


class RoundPriceTests(unittest.TestCase):
    def test_rounds_up_to_99(self):
        self.assertEqual(round_price(100, "99"), 100.99)
        self.assertEqual(round_price(100.5, "99"), 100.99)
        self.assertEqual(round_price(100.99, "99"), 100.99)

    def test_rounds_to_five_and_ten(self):
        self.assertEqual(round_price(101, "5"), 105)
        self.assertEqual(round_price(101, "10"), 110)

    def test_no_rounding(self):
        self.assertEqual(round_price(123.456, "none"), 123.46)


class PricingTests(unittest.TestCase):
    def test_cost_plus_price_hits_target_margin(self):
        result = analyse({
            "unit_cost": 100,
            "target_margin_pct": 60,
            "fixed_costs_monthly": 0,
        }, rounding="none")
        self.assertAlmostEqual(result["anchors"]["cost_plus"], 250.0, places=2)
        self.assertAlmostEqual(result["recommended"]["gross_margin_pct"], 60.0, places=1)

    def test_breakeven_and_profit(self):
        result = analyse({
            "unit_cost": 100,
            "target_margin_pct": 50,
            "fixed_costs_monthly": 1000,
            "expected_volume": 30,
        }, rounding="none")
        # price 200 -> contribution 100 -> breakeven 10 units
        self.assertEqual(result["recommended"]["breakeven_units"], 10)
        self.assertAlmostEqual(result["recommended"]["monthly_profit_at_volume"], 2000.0)

    def test_market_price_below_floor_is_flagged(self):
        result = analyse({
            "unit_cost": 300,
            "target_margin_pct": 60,
            "market_price": 400,
        }, rounding="none")
        self.assertAlmostEqual(result["recommended"]["price"], 400.0)
        self.assertTrue(result["notes"])
        self.assertIn("below the price needed", result["notes"][0])

    def test_recommended_never_exceeds_market(self):
        result = analyse({
            "unit_cost": 100,
            "target_margin_pct": 30,
            "market_price": 120,
        }, rounding="99")
        self.assertLessEqual(result["recommended"]["price"], 120)

    def test_invalid_margin_rejected(self):
        with self.assertRaises(ValueError):
            analyse({"unit_cost": 10, "target_margin_pct": 100})


class MarketSizingTests(unittest.TestCase):
    data = {
        "market": {"currency": "EGP"},
        "tam": {"total_customers": 10000, "annual_spend_per_customer": 1000},
        "sam_filters": [{"name": "A", "share": 0.5}, {"name": "B", "share": 0.4}],
        "som": {"obtainable_share": 0.1, "years": 2, "annual_growth": 0.0},
    }

    def test_tam_sam_som(self):
        result = size_market(self.data)
        self.assertEqual(result["tam"]["annual_value"], 10_000_000)
        self.assertAlmostEqual(result["sam"]["annual_value"], 2_000_000)
        self.assertAlmostEqual(result["som"]["annual_value"], 200_000)
        self.assertAlmostEqual(result["sam"]["reach_pct"], 20.0)

    def test_ramp_reaches_target_share(self):
        result = size_market(self.data)
        self.assertEqual(len(result["ramp"]), 2)
        self.assertAlmostEqual(result["ramp"][-1]["share_pct"], 10.0)
        self.assertAlmostEqual(result["ramp"][0]["share_pct"], 5.0)

    def test_bad_share_rejected(self):
        broken = dict(self.data)
        broken["sam_filters"] = [{"name": "A", "share": 1.5}]
        with self.assertRaises(ValueError):
            size_market(broken)

    def test_missing_tam_rejected(self):
        with self.assertRaises(ValueError):
            size_market({"tam": {"total_customers": 0, "annual_spend_per_customer": 0}})


if __name__ == "__main__":
    unittest.main()
