"""Team._read_state, bound in the class body in team/team.py."""
import json


def _read_state(self) -> dict:
    """Read state without locking; the caller must hold state_lock."""
    try:
        return json.loads(self.state_path().read_text())
    except (OSError, ValueError):
        return {}
