"""Start the runner when nobody holds its lock, then wait for one that is alive."""

from dan.paths.env_name import env_name
from dan.paths.runner_beat_age import runner_beat_age
from dan.timefmt.env_seconds import env_seconds
from dan.timefmt.start_wait_seconds import start_wait_seconds
from dan.zone.pause_until import pause_until
from dan.zone.run_beating import run_beating
from dan.zone.runner_held import runner_held


def ensure_runner(q, deadline=None, *, ports):
    """Start the runner when nobody holds its lock, then wait for one that holds the lock and has beaten within
    CCDAN_BUILDQ_STALE seconds, up to CCDAN_BUILDQ_START_WAIT or, when the caller gives one, its deadline
    (epoch seconds), whichever comes first. None when one is up, else why not."""
    if not runner_held(q, ports=ports) and (why := ports.rules.start_runner(ports, q)):
        return why
    stale = env_seconds(env_name("CODETEAM_BUILDQ_STALE"), 60, env=ports.env)
    until = ports.clock.now() + start_wait_seconds(ports.env)
    if deadline is not None:
        until = min(until, deadline)
    while True:
        if run_beating(runner_held(q, ports=ports), runner_beat_age(q, ports=ports), stale):
            return None
        if ports.clock.now() >= until:
            return "the runner is not alive"
        pause_until(until, ports=ports)
