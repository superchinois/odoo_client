import functools
from .rpc import RPC
from ._helpers import get_id_or_else

class API:
    def __init__(self, app_config):
        keyf = ["ODOO_DB", "ODOO_URL", "ODOO_USERNAME", "ODOO_APIKEY"]
        rpc_params = functools.reduce(lambda acc, f: acc + [getattr(app_config, f)], keyf, [])
        self.rpc = RPC(*rpc_params)
        self.o_execute = self.rpc.o_execute()
        self.get_id = get_id_or_else("XX")

    def refresh(self):
        self.o_execute = self.rpc.o_execute()

    def read_object(self, model, id_):
        domain = [[['id', '=', id_]]]
        result = self.o_execute(model, 'search_read', domain)
        return result

    def create_(self, model, data):
        # ``data`` must be wrapped in a list: Odoo's ``execute_kw`` treats the
        # ``params`` argument as the positional args to ``create``, so passing
        # the dict directly would unpack its keys as separate positional args.
        result = self.o_execute(model, "create", [data])
        return result

    def update_(self, model, list_args, dict_args):
        result = self.o_execute(model, "write", list_args, dict_args)
        return result

    def confirm_(self, model, _id):
        result = self.o_execute(model, "button_validate", [[_id]])
        return result

    def extract_from_odoo(self, model, domain, fields, more_context={}):
        result = self.o_execute(
            model, 
            "search_read", 
            [domain], 
            {"fields": ["id"] + fields, "context": {"lang": "fr_FR"} | more_context}
        )
        return result