"""Tests for the per-item ``tax_rate`` cache field.

``tax_rate`` is the customer tax percentage of a product template, taken
from ``product.template.taxes_id`` and resolved through the
``account.tax`` table already fetched by ``DAO.cache_data``.

Rules under test:
- customer taxes only (``taxes_id``), not supplier taxes
- a single percentage: the first percent-type tax in ``taxes_id`` order
- non-percent taxes (fixed amounts, divisions) never contribute
- no usable tax means ``0.0``, always a ``float``
"""

import unittest

from odoo_client.dao import DAO
from odoo_client.cache import Cache


class FakeAPI:
    """Stands in for ``API``: serves canned ``search_read`` results."""

    def __init__(self, data=None):
        self.data = data or {}
        self.refreshed = 0

    def extract_from_odoo(self, model, domain, fields, more_context=None):
        return self.data.get(model, [])

    def refresh(self):
        self.refreshed += 1


def make_dao(items, taxes):
    dao = DAO(FakeAPI())
    dao.items = items
    dao.taxes = {tax["id"]: tax for tax in taxes}
    return dao


def tax(id_, amount, amount_type="percent"):
    return {"id": id_, "amount": amount, "amount_type": amount_type,
            "name": "TVA", "company_id": [1, "Company"]}


class FillTaxesTest(unittest.TestCase):
    def test_attaches_percent_tax_as_float(self):
        dao = make_dao([{"id": 1, "taxes_id": [7]}], [tax(7, 8.5)])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 8.5)

    def test_zero_percent_tax_is_still_a_float(self):
        dao = make_dao([{"id": 1, "taxes_id": [7]}], [tax(7, 0)])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertIsInstance(dao.items[0]["tax_rate"], float)
        self.assertEqual(dao.items[0]["tax_rate"], 0.0)

    def test_item_without_tax_defaults_to_zero(self):
        dao = make_dao([{"id": 1, "taxes_id": False}], [])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 0.0)

    def test_fixed_amount_tax_is_ignored(self):
        dao = make_dao([{"id": 1, "taxes_id": [7]}], [tax(7, 5.0, "fixed")])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 0.0)

    def test_percent_tax_after_a_fixed_one_still_applies(self):
        dao = make_dao([{"id": 1, "taxes_id": [7, 8]}],
                       [tax(7, 5.0, "fixed"), tax(8, 2.1)])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 2.1)

    def test_first_percent_tax_wins_when_several_are_set(self):
        dao = make_dao([{"id": 1, "taxes_id": [7, 8]}],
                       [tax(7, 2.1), tax(8, 8.5)])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 2.1)

    def test_unknown_tax_id_is_ignored(self):
        dao = make_dao([{"id": 1, "taxes_id": [99]}], [])
        dao.compute_taxes()
        dao.fill_taxes()
        self.assertEqual(dao.items[0]["tax_rate"], 0.0)


class CacheWiringTest(unittest.TestCase):
    def test_reset_cache_surfaces_tax_rate_on_items(self):
        api = FakeAPI({
            "product.template": [
                {"id": 1, "name": "Cola", "taxes_id": [7],
                 "default_code": "COLA", "seller_ids": [], "categ_id": False,
                 "product_variant_ids": []},
            ],
            "account.tax": [tax(7, 8.5)],
            "stock.quant": [],
        })
        cache = Cache(api)
        cache.reset_cache(force=True)
        self.assertEqual(cache.items.by_id(1)["tax_rate"], 8.5)


if __name__ == "__main__":
    unittest.main()
