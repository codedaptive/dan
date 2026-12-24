from __future__ import annotations

import traceback
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.release_when_idle import release_when_idle
from dan.buildq.runner.say import say
from dan.buildq.tick_seconds import tick_seconds
from dan.paths.env_name import env_name
from dan.model.errors import LockStall
from dan.policy.num import num

if TYPE_CHECKING:
    from dan.buildq.runner.runner import Runner


def serve_loop(runner: Runner, q: Path, lock: int, once: bool) -> str:
    if once:
        try:
            runner.tick()
        finally:
            runner.ports.files.unlock(lock)
        return "once"
    _loop(runner, q, lock)
    return "idle"


def _loop(runner: Runner, q: Path, lock: int) -> None:
    ports = runner.ports
    tick = tick_seconds(ports.env)
    idle_exit = num(ports.env.get(env_name("CODETEAM_BUILDQ_IDLE_EXIT")), 0)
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
