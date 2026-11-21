import json

from zone_guard.state_file import state_file


def save_state(s):
    try:
        state_file().parent.mkdir(parents=True, exist_ok=True)
        state_file().write_text(json.dumps(s))
    except OSError:
        pass
