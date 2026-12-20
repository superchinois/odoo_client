import datetime as dt
from .dao import DAO
from ._helpers import index_on_id, _map, get_values, merge_into

class ByIdObject:
    def __init__(self, aMap):
        self._map = aMap

    def to_dict(self):
        return self._map

    def values(self):
        return self._map.values()

    def by_id(self, id, default=None):
        """Returns the object for the given ID, or default (None) if not found."""
        return self._map.get(id, default)


class Cache:
    def __init__(self, odoo_api):
        self._initialized = False
        self._last_updated = dt.datetime.now()
        self._api = odoo_api
        self._dao = DAO(self._api)
        self._data_cache = {'id2obj': {}}
        _fields = ['partners', 'suppliers', 'variants', 'items']
        for f in _fields:
            self._data_cache['id2obj'][f] = ByIdObject({})

    @property
    def dao(self):
        return self._dao

    def reset_cache(self, force=False):
        time_buffer_in_seconds = 3600
        now = dt.datetime.now()
        outdated = (now - self._last_updated).total_seconds() > time_buffer_in_seconds
        if force or not self._initialized or outdated:
            self.dao.cache_data()
            self.dao.compute_quants()
            self.dao.compute_taxes()
            # Must run before _compute_maps(), which copies item keys.
            self.dao.fill_taxes()
            self.dao.fill_stock()
            self._compute_maps()
            # Only set initialization & timestamps after successful completion
            self._last_updated = now
            self._initialized = True

    def _compute_maps(self):
        partner_id_map = index_on_id(
            self._api.extract_from_odoo('res.partner', [], ['name', 'ref', 'category_id', 'property_product_pricelist', 'child_ids', 'type', 'is_company', 'barcode'])
        )
        product_supplierinfos = self._api.extract_from_odoo('product.supplierinfo', [], ['partner_id', 'product_tmpl_id', 'price', 'product_name', 'product_code'])
        fields = ['id', 'partner_id', 'product_name', 'product_code', 'price']
        seller_ids_to_suppliers = {}
        for row in _map(get_values(fields), product_supplierinfos):
            row_id = row[0]
            partner_field = row[1]  # May be [partner_id, partner_name] OR False if unset in Odoo

            # Safe extraction handling False / None / empty states
            if partner_field and isinstance(partner_field, (list, tuple)) and len(partner_field) >= 2:
                p_id = partner_field[0]
                p_name = partner_field[1]
            else:
                p_id = None
                p_name = None

            seller_ids_to_suppliers[row_id] = {
                'id': row_id,
                'partner_id': partner_field,
                'cardname': p_name,
                **dict(zip(fields[2:], row[2:]))
            }
        id_to_items = index_on_id(self._dao.items)

        odoo_items = _map(lambda x: x | {'product_id': [x['id']]}, self._dao.items)
        odoo_aa = merge_into(odoo_items, id_to_items, 'product_id', ['default_code', 'seller_ids', 'categ_id', 'name', 'onhand'])
        
        variant_ids_to_ids = {}
        for item in odoo_aa:
            # Safely grab variants from already-fetched data
            variants = item.get('product_variant_ids', [])
            for v in variants:
                variant_ids_to_ids[v] = item

        cache_id2 = self._data_cache['id2obj']
        cache_id2['partners'] = ByIdObject(partner_id_map)
        cache_id2['suppliers'] = ByIdObject(seller_ids_to_suppliers)
        cache_id2['items'] = ByIdObject(id_to_items)
        cache_id2['variants'] = ByIdObject(variant_ids_to_ids)
        self._data_cache['items'] = odoo_aa

    @property
    def partners(self) -> ByIdObject:
        return self._data_cache['id2obj']['partners']

    @property
    def suppliers(self) -> ByIdObject:
        return self._data_cache['id2obj']['suppliers']

    @property
    def variants(self) -> ByIdObject:
        return self._data_cache['id2obj']['variants']

    @property
    def items(self) -> ByIdObject:
        return self._data_cache['id2obj']['items']