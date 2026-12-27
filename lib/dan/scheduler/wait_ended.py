from collections.abc import Collection

from dan.ports.clock import Clock
from dan.ports.terminals import Terminals
from dan.scheduler.live_at import live_at


def wait_ended(terminals: Terminals | None, clock: Clock, addresses: Collection[str], limit: float) -> list[str]:
    if terminals is None:
        return []
    deadline = clock.now() + limit
    while True:
        still = [address for address in addresses if live_at(terminals, address) is not None]
        if not still or clock.now() >= deadline:
            return still
        clock.sleep(2)
