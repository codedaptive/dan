import json

from dan.hooks.zone_guard.state_file import state_file


def save_state(ctx, s):
    try:
        ctx.ports.files.ensure_folder(state_file(ctx).parent)
        ctx.ports.files.write(state_file(ctx), json.dumps(s))
    except OSError:
        pass
