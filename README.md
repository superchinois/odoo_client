## Directory Layout
```
odoo_client/
├── __init__.py      # Exports Cache, API, RPC
├── rpc.py           # RPC (JSON-RPC transport layer)
├── api.py           # API (Odoo CRUD & search_read helper)
├── dao.py           # DAO (Data access logic & search filtering)
└── cache.py         # Cache & ByIdObject (In-memory caching logic)
```