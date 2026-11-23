"""Sleep one poll tick, never past a deadline."""
import time

from zone_tool.env_seconds import env_seconds


def pause_until(deadline):
    """Sleep one CODETEAM_BUILDQ_TICK, cut short at the deadline (epoch seconds) when one is given; a full tick when
    it is None or 0. Clamped at 0 because a caller can reach this after its deadline, and time.sleep refuses a
    negative value."""
    tick = env_seconds("CODETEAM_BUILDQ_TICK", 1)
    time.sleep(max(0.0, min(tick, deadline - time.time())) if deadline else tick)
