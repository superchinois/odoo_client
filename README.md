## Directory Layout
```
odoo_client/
├── __init__.py      # Exports Cache, API, RPC
├── rpc.py           # RPC (JSON-RPC transport layer)
├── api.py           # API (Odoo CRUD & search_read helper)
├── dao.py           # DAO (Data access logic & search filtering)
└── cache.py         # Cache & ByIdObject (In-memory caching logic)
```

## Tests
```
python3 -m unittest discover -s tests -v
```

## Item fields set by the cache
`Cache.items` entries carry, in addition to the raw Odoo fields:
`onhand` (float, aggregated stock) and `tax_rate` (float, the single
customer tax percentage, `0.0` when the product has none).