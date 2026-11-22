"""Start the runner when nobody holds its lock, then wait for one that is alive."""
import time

from zone_tool.beat_age import beat_age
from zone_tool.env_seconds import env_seconds
from zone_tool.runner_held import runner_held
from zone_tool.start_runner import start_runner


def ensure_runner(q, deadline=None):
    """Start the runner when nobody holds its lock, then wait for one that holds the lock and has beaten within
    CODETEAM_BUILDQ_STALE seconds, up to CODETEAM_BUILDQ_START_WAIT or the caller's deadline (epoch seconds),
    whichever comes first; None as the deadline sets no cap. None when one is up, else why not."""
    if not runner_held(q) and (why := start_runner(q)):
        return why
    stale = env_seconds("CODETEAM_BUILDQ_STALE", 60)
    until = time.time() + env_seconds("CODETEAM_BUILDQ_START_WAIT", 10)
    if deadline is not None:
        until = min(until, deadline)
    while True:
        age = beat_age(q)
        if runner_held(q) and age is not None and age <= stale:
            return None
        if time.time() >= until:
            return "the runner is not alive"
        time.sleep(env_seconds("CODETEAM_BUILDQ_TICK", 1))
