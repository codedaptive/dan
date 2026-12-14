"""Seconds since the runner's last heartbeat; None when it has written none."""

from dan.zone.read_runner_state import read_runner_state


def beat_age(q, *, ports):
    """Seconds since the runner's last heartbeat; None when it has written none."""
    beat = (read_runner_state(q, ports=ports) or {}).get("beat")
    return ports.clock.now() - beat if isinstance(beat, (int, float)) else None
