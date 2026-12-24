"""Sleep one poll tick, never past a deadline."""

from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds


def pause_until(deadline, *, ports):
    """Sleep one CCDAN_BUILDQ_TICK, cut short at the deadline (epoch seconds) when one is given; a full tick when
    it is None or 0. Clamped at 0 because a caller can reach this after its deadline, and ports.clock.sleep refuses a
    negative value."""
    tick = env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1, env=ports.env)
    ports.clock.sleep(max(0.0, min(tick, deadline - ports.clock.now())) if deadline else tick)
