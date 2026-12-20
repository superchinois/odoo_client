import datetime as dt
import functools
from ._helpers import eq_, in_, take, to_odoo_fields, index_on_id, _filter

class DAO:
    item_fields = [
        'barcode', 'barcode_ids', 'categ_id', 'default_code', 'name',
        'list_price', 'packaging_ids', 'pos_uom_default', 'product_uom_category_id',
        'sale_ok', 'seller_ids', 'standard_price', 'taxes_id', 'weight', 'uom_id', 'product_tag_ids',
        'product_variant_ids'  # <-- Added here
    ]
    sq_fields = [
        "id", "inventory_quantity", "location_id", "lot_id", "on_hand", "package_id", 
        "product_id", "product_tmpl_id", "quantity", "product_uom_id", 
        "inventory_quantity_set", "warehouse_id"
    ]
    packaging_f = ['product_id.0', 'qty', 'product_uom_id']

    def __init__(self, api):
        self._api = api
        self.items = []
        self.quants = False

    def get_api(self):
        return self._api

    def set_items(self, items):
        self.items = items

    def cache_data(self):
        try: 
            self.items = self._api.extract_from_odoo("product.template", [], self.item_fields)
            self.packs = self._api.extract_from_odoo("product.packaging", eq_("name", "COL"), to_odoo_fields(self.packaging_f))
            self.taxes = index_on_id(self._api.extract_from_odoo("account.tax", eq_('company_id', 1), ["name", "amount", "amount_type", "company_id"]))
            self.uoms = index_on_id(self._api.extract_from_odoo("uom.uom", [], ["factor_inv"]))
            self.sellers = index_on_id(self._api.extract_from_odoo("res.partner", [["supplier_rank", ">", 0]], ["name"]))
        except Exception as e:
            # Refresh session to fix expired tokens/IDs, then fail early
            self._api.refresh()
            raise RuntimeError(f"Failed to fetch cache data from Odoo: {e}") from e

    def get_ext_wh_quants(self):
        sq_domain = in_("warehouse_id", [2, 3, 4])
        external_quants = self._api.extract_from_odoo("stock.quant", sq_domain, self.sq_fields)
        return external_quants

    def get_weights(self, from_items):
        if self.items:
            return index_on_id(_filter(lambda x: x['id'] in from_items, self.items))
        return {}

    def get_colisages(self):
        if self.packs:
            return {u["product_id"][0]: {'qty': u["qty"]} for u in self.packs}
        return {}

    def search_for(self, term):
        words = term.split()
        if not words:
            return list(self.items)
        head = words[0]
        name_of = take('name')

        filtered = [item for item in self.items if all(w in name_of(item) for w in words)]

        def rank(item):
            name = name_of(item)
            if name.startswith(term):
                return 0
            if name.startswith(head):
                return 1
            return 2

        return sorted(filtered, key=rank)

    def compute_quants(self):
        sq_domain = eq_("warehouse_id", 1)
        self.quants = self._api.extract_from_odoo("stock.quant", sq_domain, self.sq_fields)
        # Pre-aggregate stock totals instead of storing raw quant lists
        self.onhand = self._compute_stock_sis(self.quants)
        self.stock_updatedAt = dt.datetime.now()

    def _compute_stock_sis(self, quants):
        """Single pass O(M): sums quantity directly per itemcode."""
        onhand_totals = {}
        for q in quants:
            # Safely grab the product_tmpl_id (assumes Odoo Many2one tuple [id, name])
            if not q.get('product_tmpl_id'):
                continue
            itemcode = q['product_tmpl_id'][0]
            
            # Direct accumulation
            onhand_totals[itemcode] = onhand_totals.get(itemcode, 0) + q.get('quantity', 0)
            
        return onhand_totals

    def stock_for(self, itemcode):
        """O(1) dictionary lookup instead of O(M) list reduction."""
        return self.onhand.get(itemcode, 0)

    def fill_stock(self):
        """O(N) iteration with O(1) lookups per product."""
        for item in self.items:
            item['onhand'] = self.stock_for(item["id"])
            
        # FIX: Also fixes the NameError bug (self.items instead of items)
        return self.items

    def compute_taxes(self):
        """Index percent-type taxes as ``{tax_id: amount}``.

        Fixed-amount and division taxes are dropped: their ``amount`` is not
        a percentage and must not end up on an item as a rate.
        """
        self.tax_rates = {
            tax_id: float(tax["amount"])
            for tax_id, tax in (self.taxes or {}).items()
            if tax.get("amount_type") == "percent"
        }

    def fill_taxes(self):
        """Attach each item's single customer tax percentage.

        ``taxes_id`` is the template's customer-tax list; the first percent
        entry that resolves wins. Items with no usable tax get ``0.0``, so
        the field is always a float.
        """
        for item in self.items:
            item['tax_rate'] = next(
                (self.tax_rates[tax_id]
                 for tax_id in item.get('taxes_id') or []
                 if tax_id in self.tax_rates),
                0.0,
            )
        return self.items