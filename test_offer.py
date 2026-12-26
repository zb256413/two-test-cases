"""Independent examples, invariants, CLI output and chart consistency."""

from dataclasses import FrozenInstanceError
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

import chart
from offer import estimate, first_free_with_coupon, parse_usd, preview, saving, usd


class CouponExamples(unittest.TestCase):
    def test_saving_on_items_can_raise_the_amount_due(self):
        result = preview(6_600)
        self.assertEqual(result.current.due, 6_600)
        self.assertEqual(result.offered.discount, 495)
        self.assertEqual(result.offered.goods, 6_105)
        self.assertEqual(result.offered.postage, 725)
        self.assertEqual(result.offered.due, 6_830)
        self.assertEqual(result.change, 230)
        self.assertIn("$2.30 more", result.message())

    def test_first_change_in_shipping_eligibility(self):
        below = preview(6_399)
        self.assertEqual((below.current.due, below.offered.due), (7_124, 6_644))
        self.assertEqual(below.change, -480)
        at = preview(6_400)
        self.assertEqual((at.current.due, at.offered.due), (6_400, 6_645))
        self.assertEqual(at.change, 245)

    def test_one_extra_cent_removes_the_delivery_charge(self):
        edge = first_free_with_coupon()
        self.assertEqual(edge, 6_919)
        left, right = preview(edge - 1), preview(edge)
        self.assertEqual((left.offered.goods, right.offered.goods), (6_399, 6_400))
        self.assertEqual((left.offered.postage, right.offered.postage), (725, 0))
        self.assertEqual((left.offered.due, right.offered.due), (7_124, 6_400))
        self.assertEqual(left.offered.due - right.offered.due, 724)
        self.assertEqual((left.change, right.change), (206, -519))

    def test_identical_final_bills_have_different_shipping_eligibility(self):
        paid = preview(6_135).offered
        free = preview(6_919).offered
        self.assertEqual(paid.due, free.due)
        self.assertEqual((paid.goods, paid.postage), (5_675, 725))
        self.assertEqual((free.goods, free.postage), (6_400, 0))

    def test_losing_free_shipping_can_still_be_a_good_deal(self):
        cheaper = preview(6_600, fee=325)
        self.assertEqual(cheaper.current.postage, 0)
        self.assertEqual(cheaper.offered.postage, 325)
        self.assertEqual(cheaper.offered.due, 6_430)
        self.assertEqual(cheaper.change, -170)
        self.assertIn("save $1.70", cheaper.message())

    def test_equal_totals_do_not_advertise_savings(self):
        tie = preview(6_600, fee=495)
        self.assertEqual(tie.change, 0)
        self.assertIn("unchanged", tie.message())

    def test_empty_basket_and_subcent_discount(self):
        empty = preview(0)
        self.assertEqual(empty.current.due, 0)
        self.assertEqual(empty.offered.due, 0)
        self.assertEqual(preview(1).change, 0)
        self.assertEqual(preview(1).offered.postage, 725)

    def test_half_cent_rounds_up_on_the_discount_once_per_basket(self):
        self.assertEqual([saving(x) for x in (59, 60, 61)], [4, 5, 5])
        self.assertEqual(saving(30 + 30), 5)
        self.assertEqual(saving(30) + saving(30), 4)

    def test_previews_are_immutable(self):
        before = preview(6_600)
        with self.assertRaises(FrozenInstanceError):
            before.offered.discount = 0
        self.assertEqual(before, preview(6_600))

    def test_all_10001_baskets_through_100_dollars(self):
        # Independent reference calculation. Decimal is confined to this test.
        costs_more = []
        previous_goods = 0
        for cents in range(10_001):
            expected_cut = int((Decimal(cents) * Decimal("0.075")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            ))
            goods = cents - expected_cut
            regular = cents + (725 if 1 <= cents <= 6_399 else 0)
            offered = goods + (725 if 1 <= goods <= 6_399 else 0)
            result = preview(cents)
            self.assertEqual(result.current.due, regular, cents)
            self.assertEqual(result.offered.due, offered, cents)
            self.assertEqual(result.change, offered - regular, cents)
            self.assertIn(result.offered.goods - previous_goods, (0, 1))
            previous_goods = result.offered.goods
            if result.change > 0:
                costs_more.append(cents)
        self.assertEqual(costs_more, list(range(6_400, 6_919)))


class InputsAndOutputs(unittest.TestCase):
    def test_dollar_strings_to_cents_without_floats(self):
        for given, cents in [("0", 0), ("1.2", 120), ("0.29", 29), ("69.19", 6_919)]:
            self.assertEqual(parse_usd(given), cents)
            self.assertEqual(parse_usd(usd(cents)[1:]), cents)
        for text in ("", "$5.25", "2.345", "1.", "-1.50", "NaN", "1e3", " 1.00"):
            with self.assertRaises(ValueError):
                parse_usd(text)

    def test_rejects_invalid_types_fractions_and_negatives(self):
        for bad in [None, True, "17", 6_600.0, 6.5]:
            with self.assertRaises(TypeError):
                preview(bad)
            with self.assertRaises(TypeError):
                preview(6_600, fee=bad)
        with self.assertRaises(TypeError):
            estimate(6_600, use_coupon=1)
        with self.assertRaises(ValueError):
            preview(-1)
        with self.assertRaises(ValueError):
            preview(6_600, fee=-1)

    def test_cli_reports_a_price_for_both_choices(self):
        script = Path(__file__).with_name("offer.py")
        result = subprocess.run(
            [sys.executable, "-B", str(script), "66.00"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout.splitlines(), [
            "Current   $66.00 goods + $0.00 shipping = $66.00",
            "Offered   $61.05 goods + $7.25 shipping = $68.30",
            "Keep the current price. The coupon would cost $2.30 more.",
            "Free shipping with this coupon starts at $69.19 before discount.",
        ])

    def test_chart_is_reproducible_and_contains_both_full_series(self):
        saved = chart.OUTPUT.read_text(encoding="utf-8")
        self.assertEqual(saved, chart.render())
        graph = ET.fromstring(saved)
        lines = graph.findall(".//{http://www.w3.org/2000/svg}polyline")
        self.assertEqual([line.get("id") for line in lines], ["current", "coupon"])
        self.assertEqual([len(line.get("points").split()) for line in lines], [1_401, 1_401])
        self.assertIn("$69.18 → $71.24", saved)
        self.assertIn("$69.19 → $64.00", saved)


if __name__ == "__main__":
    unittest.main()
