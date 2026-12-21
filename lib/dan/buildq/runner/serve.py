from __future__ import annotations

import os
import traceback
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.release_when_idle import release_when_idle
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.say import say
from dan.buildq.tick_seconds import tick_seconds
from dan.model.errors import LockStall
from dan.policy.num import num

if TYPE_CHECKING:
    from dan.buildq.runner.runner import Runner


def serve(runner: Runner, q: Path, lock: int, once: bool) -> int:
    """The runner's loop: a decision each tick until --once is done or an idle runner gives up its lock."""
    ports = runner.ports
    try:
        with ports.proc.interrupt_on_term():
            if once:
                try:
                    runner.tick()
                finally:
                    ports.files.unlock(lock)
            else:
                _loop(runner, q, lock)
    except KeyboardInterrupt:
        runner_log(ports, q, f"exit: signal 15 SIGTERM, sender unknown, ppid={os.getppid()}")
        return 143
    except Exception as error:
        runner_log(ports, q, f"exit: {type(error).__name__}: {error}")
        raise
    runner_log(ports, q, "exit 0: once" if once else "exit 0: idle")
    return 0


def _loop(runner: Runner, q: Path, lock: int) -> None:
    ports = runner.ports
    tick = tick_seconds(ports.env)
    idle_exit = num(ports.env.get("CODETEAM_BUILDQ_IDLE_EXIT"), 0)
    busy_at, last_error = ports.clock.monotonic(), ""
    while True:
        try:
            busy = runner.tick()
        except Exception as raised:
            error = f"buildq: {raised}" if isinstance(raised, LockStall) else traceback.format_exc()
            if error != last_error:
                say(error)
            last_error, busy = error, True
        busy_at = ports.clock.monotonic() if busy else busy_at
        if idle_exit and ports.clock.monotonic() - busy_at >= idle_exit:
            if (lock := release_when_idle(ports, q, lock, runner.queue)) is None:
                return
            busy_at = ports.clock.monotonic()
        ports.clock.sleep(tick)
