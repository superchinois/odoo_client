"""Internal helpers for the `odoo` package.

This module makes the `odoo` package self-sufficient: anything it needs
to function (Odoo-flavored primitives and the small subset of generic
functional helpers we actually use) is defined here. The package no
longer depends on `app.utils.function_utils` or any other external
helper module.

Subdivided into two sections:

1. **Odoo-specific primitives** — depend on Odoo result shape
   (search_read output, domain DSL, dotted field paths).
2. **Generic functional helpers** — pure list/dict operations that
   happen to be used by Odoo code. Kept local so the package stays
   droppable. Implemented to mirror the behavior of the originals in
   `app.utils.function_utils`.
"""

# =====================================================================
# 1. Odoo-specific primitives
# =====================================================================


def get_id_or_else(else_value):
    """Return the single id of an Odoo search_read result, or a default.

    Odoo's `search_read` returns a list of dicts with shape
    `[{'id': 42, ...}]`. If exactly one record is returned, return its
    id; otherwise return `else_value`.
    """

    def _get(odoo_result):
        if len(odoo_result) == 1:
            return odoo_result[0]["id"]
        return else_value

    return _get


def eq_(field, value):
    """Build an Odoo domain leaf for equality: `[(field, '=', value)]`."""
    return [[field, "=", value]]


def in_(field, values):
    """Build an Odoo domain leaf for membership: `[(field, 'in', values)]`."""
    return [[field, "in", values]]


def id_eq(value):
    """Build an Odoo domain leaf filtering by id: `[('id', '=', value)]`."""
    return [["id", "=", value]]


def id_in(values):
    """Build an Odoo domain leaf filtering by id list: `[('id', 'in', values)]`."""
    return [["id", "in", values]]


def dot_split(value):
    """Split a dotted field path on `.` (e.g. `'product_id.name'` → `['product_id', 'name']`)."""
    return value.split(".")


def to_odoo_fields(fields):
    """Reduce a list of dotted field names to their top-level Odoo field names.

    Example:
        ['product_id.name', 'product_id.default_code', 'qty']
        → ['product_id', 'qty']
    """
    radicals = map(lambda x: x.split(".")[0], fields)
    result = []
    for r in radicals:
        if r not in result:
            result.append(r)
    return result


def nth(index):
    """Return a function that extracts element `index` from a sequence."""
    def _take(x):
        return x[index]
    return _take


def take(field):
    """Return a function that extracts `field` from a dict, or False if absent."""
    def _take_field(x):
        if field in x:
            return x[field]
        return False
    return _take_field


def get_values(dot_fields):
    """Return a function that extracts dotted-path values from a dict.

    `dot_fields` is a list like `['id', 'product_id.0', 'product_id.1']`.
    For each field, returns the value at that path. For a dotted path
    like `'product_id.0'`, interprets the parent as an Odoo Many2one
    tuple/list `[id, name]` and returns the element at the given index,
    or False if the parent is falsy.
    """
    fields = list(map(dot_split, dot_fields))

    def _value_of(field_parts, data):
        if len(field_parts) > 1:
            parent = data[field_parts[0]]
            if not parent:
                return False
            idx = int(field_parts[1])
            return parent[idx] if idx < len(parent) else False
        return data[field_parts[0]]

    def _get(data):
        return [_value_of(f, data) for f in fields]
    return _get


# =====================================================================
# 2. Generic functional helpers (inlined; no external dep)
# =====================================================================


def _map(fn, iterable):
    """`list(map(fn, iterable))`."""
    return list(map(fn, iterable))


def _filter(fn, iterable):
    """`list(filter(fn, iterable))`."""
    return list(filter(fn, iterable))


def _in(container):
    """Return a predicate `x in container`."""
    def _is_in(x):
        return x in container
    return _is_in


def index_on_id(data):
    """Index a list of dict-shaped records by their `id` field.

    Input:  `[{'id': 1, 'name': 'a'}, {'id': 2, 'name': 'b'}]`
    Output: `{1: {'id': 1, 'name': 'a'}, 2: {'id': 2, 'name': 'b'}}`
    """
    return {r["id"]: {k: v for k, v in r.items()} for r in data}


def merge_into(objects, data, on_field, inserting_fields, renamed=None):
    """Merge fields from a lookup dict into a list of objects via a Many2one field.

    - `objects` is a list of dicts; each must have `on_field` whose value
      is an Odoo Many2one tuple `[id, ...]` (or falsy).
    - `data` is a dict of the shape produced by `index_on_id`
      (`{id: {field1: ..., field2: ...}}`).
    - `inserting_fields` are the keys in `data` to copy into each object.
    - `renamed`, if given, must be a list of the same length mapping each
      inserting field to an output key. If omitted, output keys equal
      input keys.

    Each object is mutated in place and also returned.
    """
    if renamed is None:
        renamed = list(inserting_fields)

    pairs = list(zip(inserting_fields, renamed))
    data_ids = set(data.keys())

    for obj in objects:
        field_value = obj.get(on_field)
        for src_field, out_field in pairs:
            obj[out_field] = False
            if not field_value:
                continue
            try:
                numeric_values = filter(lambda x: str(x).isnumeric(), field_value)
                matches = [v for v in numeric_values if v in data_ids]
                if matches:
                    obj[out_field] = data[matches[0]][src_field]
            except Exception as exc:
                raise RuntimeError(f"merge_into failed on object {obj!r}") from exc
    return objects
