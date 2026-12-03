import os
from pathlib import Path
import sys
import time

from buildq.runner.lock_stall import LockStall
from buildq.runner.num import num
from buildq.runner.release_when_idle import release_when_idle
from buildq.runner.runner import Runner
from buildq.runner.tick_seconds import tick_seconds


def serve(runner: Runner, q: Path, lock: int, once: bool) -> int:
    """The runner's loop: a decision each tick until --once is done or an idle runner gives up its lock."""
    tick = tick_seconds()
    idle_exit = num(os.environ.get("CODETEAM_BUILDQ_IDLE_EXIT"), 0)
    busy_at, last_error = time.monotonic(), ""
    while True:
        try:
            busy = runner.tick()
        except Exception as raised:
            if once:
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
            return 0
        busy_at = time.monotonic() if busy else busy_at
        if idle_exit and time.monotonic() - busy_at >= idle_exit:
            if (lock := release_when_idle(q, lock, runner.queue)) is None:
                return 0
            busy_at = time.monotonic()
        time.sleep(tick)
