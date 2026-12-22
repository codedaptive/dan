import signal
from contextlib import suppress
from pathlib import Path

from dan.model.errors import ProcessError
from dan.timefmt.env_seconds import env_seconds
from dan.zone.ports import Ports
from dan.zone.read_job import read_job

_KILL_AFTER = 10


def fallback_stop(q: Path, ticket: str, child: int, *, ports: Ports) -> int:
    tick = env_seconds("CODETEAM_BUILDQ_TICK", 1, env=ports.env)
    kill_at = None
    killed = False
    timeout = tick
    while (rc := ports.proc.wait(child, timeout=timeout)) is None:
        if killed:
            continue
        if kill_at is None:
            if (read_job(q, ticket, ports=ports) or {}).get("stopped") is None:
                continue
            with suppress(ProcessError):
                ports.proc.kill_tree(child, signal.SIGTERM)
            kill_at = ports.clock.monotonic() + _KILL_AFTER
        remaining = kill_at - ports.clock.monotonic()
        if remaining > 0:
            timeout = min(tick, remaining)
        else:
            with suppress(ProcessError):
                ports.proc.kill_tree(child, signal.SIGKILL)
            killed = True
            timeout = tick
    return rc
