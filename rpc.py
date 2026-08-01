import requests

class RPC:
    """JSON-RPC client for Odoo."""
    def __init__(self, db, url, username, password):
        self._db = db
        self._username = username
        self._password = password
        self._url = url
        self._endpoint = url.rstrip("/") + "/jsonrpc"
        self._uid = None
        self._o_execute = None
        self._session = requests.Session()

    def _call(self, service, method, *args):
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "service": service,
                "method": method,
                "args": list(args),
            },
            "id": 1,
        }
        resp = self._session.post(
            self._endpoint,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        result = resp.json()
        if result.get("error"):
            raise RuntimeError(result["error"])
        return result["result"]

    def set_execute_(self, db, uid, password):
        def _execute(model, method, params=[[]], context={}):
            return self._call("object", "execute_kw",
                              db, uid, password, model, method, params, context)
        return _execute

    def uid(self):
        if not self._uid:
            self.login()
        return self._uid

    def login(self):
        self._uid = self._call("common", "login", self._db, self._username, self._password)
        if not self._uid:
            raise RuntimeError("Odoo authentication failed (check db/username/password)")

    def o_execute(self):
        if not self._o_execute:
            self._o_execute = self.set_execute_(self._db, self.uid(), self._password)
        return self._o_execute