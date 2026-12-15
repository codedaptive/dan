import json


def save_state(ctx, s):
    try:
        ctx.ports.files.ensure_folder(ctx.CONTEXT_STATE.parent)
        ctx.ports.files.write(ctx.CONTEXT_STATE, json.dumps(s))
    except OSError:
        pass
