from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dan.policy.num import num
from dan.buildq.runner.release_when_idle import release_when_idle
from dan.buildq.tick_seconds import tick_seconds
from dan.model.errors import LockStall

if TYPE_CHECKING:
    from dan.buildq.runner.runner import Runner


def serve(runner: Runner, q: Path, lock: int, once: bool) -> int:
    """The runner's loop: a decision each tick until --once is done or an idle runner gives up its lock."""
    ports = runner.ports
    tick = tick_seconds(ports.env)
    idle_exit = num(ports.env.get("CODETEAM_BUILDQ_IDLE_EXIT"), 0)
    busy_at, last_error = ports.clock.monotonic(), ""
    while True:
        try:
            busy = runner.tick()
        except Exception as raised:
            if once:
                ports.files.unlock(lock)
                raise
            # No end-of-tick heartbeat, and the next tick writes no wait beat, so a runner whose ticks keep raising goes
            # stale, and clients run their builds themselves. A lock stall is expected while a holder keeps Q/.lock:
            # its one line says which job and why, with no traceback.
            import traceback
            error = f"buildq: {raised}" if isinstance(raised, LockStall) else traceback.format_exc()
            if error != last_error:
                print(error, file=sys.stderr, flush=True)
            last_error, busy = error, True
        if once:
            ports.files.unlock(lock)
            return 0
        busy_at = ports.clock.monotonic() if busy else busy_at
        if idle_exit and ports.clock.monotonic() - busy_at >= idle_exit:
            if (lock := release_when_idle(ports, q, lock, runner.queue)) is None:
                return 0
            busy_at = ports.clock.monotonic()
        ports.clock.sleep(tick)
