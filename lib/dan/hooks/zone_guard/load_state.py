import json


def load_state(ctx):
    try:
        return json.loads(ctx.ports.files.read_text(ctx.CONTEXT_STATE))
    except (OSError, ValueError):
        return {}
