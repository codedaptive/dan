import json

from dan.hooks.zone_guard.state_file import state_file


def load_state(ctx):
    try:
        return json.loads(ctx.ports.files.read_text(state_file(ctx)))
    except (OSError, ValueError):
        return {}
