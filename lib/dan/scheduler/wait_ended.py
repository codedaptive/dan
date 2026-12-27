from collections.abc import Collection

from dan.model.errors import TerminalError
from dan.ports.clock import Clock
from dan.ports.terminals import Terminals


def wait_ended(terminals: Terminals | None, clock: Clock, addresses: Collection[str], limit: float) -> list[str]:
    if terminals is None:
        return []
    deadline = clock.now() + limit
    while True:
        still = []
        for address in addresses:
            try:
                if terminals.get(address).state == "live":
                    still.append(address)
            except TerminalError as error:
                if error.kind != "not_found":
                    raise
        if not still or clock.now() >= deadline:
            return still
        clock.sleep(2)
