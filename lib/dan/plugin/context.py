import json


def context(ports):
    try:
        return json.loads(ports.environ.get("HERDR_PLUGIN_CONTEXT_JSON") or "{}")
    except ValueError:
        return {}
