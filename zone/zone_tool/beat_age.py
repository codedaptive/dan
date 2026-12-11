"""Seconds since the runner's last heartbeat; None when it has written none."""
import time

from zone_tool.read_runner_state import read_runner_state


def beat_age(q):
    """Seconds since the runner's last heartbeat; None when it has written none."""
    beat = (read_runner_state(q) or {}).get("beat")
    return time.time() - beat if isinstance(beat, (int, float)) else None
