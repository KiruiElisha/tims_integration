"""
Discounts on the TIMS receipt.

A sale's line is declared at its price list price with the discount shown
separately, while the amount and VAT declared stay what the customer paid.

Run with::

    ./env/bin/python -m unittest discover \\
        -s apps/tims_integration/tims_integration/tests -t apps/tims_integration
"""

import unittest
from unittest.mock import patch

import frappe

from tims_integration.services import rest


def line(net_rate, qty=1, price_list_rate=0):
	return frappe._dict(
		item_code="ITEM-1",
		item_name="Item 1",
		qty=qty,
		base_net_rate=net_rate,
		base_price_list_rate=price_list_rate,
	)


@patch.object(rest, "get_hs_code", return_value="0022.12.00")
class TestDiscountLines(unittest.TestCase):
	def test_line_discount_shows_list_price_and_discount(self, _hs):
		# Price list 116 incl. VAT, sold at 100 net (116 -> 87 net after discount).
		item, taxable, tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=75, qty=2, price_list_rate=100), "VAT 16%", 16)
		self.assertEqual(item["unitPrice"], 116)
		self.assertEqual(item["discount"], 58)
		self.assertEqual(taxable, 150)
		self.assertAlmostEqual(tax, 24)
		self.assertEqual(round(item["unitPrice"] * item["quantity"] - item["discount"], 2), 174)

	def test_inclusive_price_list_is_not_taxed_again(self, _hs):
		item, _taxable, _tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=75, price_list_rate=116), "VAT 16%", 16, prices_include_tax=True)
		self.assertEqual(item["unitPrice"], 116)
		self.assertEqual(item["discount"], 29)

	def test_no_discount_declares_the_line_as_before(self, _hs):
		item, taxable, _tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=100, qty=3, price_list_rate=100), "VAT 16%", 16)
		self.assertEqual(item["unitPrice"], 116)
		self.assertEqual(item["discount"], 0)
		self.assertEqual(taxable, 300)

	def test_rate_above_price_list_sends_no_discount(self, _hs):
		item, _taxable, _tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=120, price_list_rate=100), "VAT 16%", 16)
		self.assertEqual(item["unitPrice"], 139.2)
		self.assertEqual(item["discount"], 0)

	def test_missing_price_list_rate_sends_no_discount(self, _hs):
		item, _taxable, _tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=50, price_list_rate=None), "Exempt", 0)
		self.assertEqual(item["unitPrice"], 50)
		self.assertEqual(item["discount"], 0)

	def test_return_lines_use_the_quantity_without_its_sign(self, _hs):
		item, taxable, _tax, _cat, _assumed = rest.calculate_tax(
			line(net_rate=75, qty=-2, price_list_rate=100), "VAT 16%", 16)
		self.assertEqual(item["quantity"], 2)
		self.assertEqual(item["unitPrice"], 116)
		self.assertEqual(item["discount"], 58)
		self.assertEqual(taxable, -150)
