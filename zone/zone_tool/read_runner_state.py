"""The runner's state file (queue-runner.json beside Q), or None when unreadable."""
import json


def read_runner_state(q):
    try:
        state = json.loads((q.parent / "queue-runner.json").read_text())
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None
