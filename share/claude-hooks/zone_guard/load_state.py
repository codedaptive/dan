import json

from zone_guard.state_file import state_file


def load_state():
    try:
        return json.loads(state_file().read_text())
    except (OSError, ValueError):
        return {}
