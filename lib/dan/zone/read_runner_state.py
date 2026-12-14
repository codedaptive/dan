"""The runner's state file (queue-runner.json beside Q), or None when unreadable."""
import json


def read_runner_state(q, *, ports):
    try:
        state = json.loads(ports.files.read_text(q.parent / "queue-runner.json"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None
