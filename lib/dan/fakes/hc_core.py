from collections.abc import Mapping

from dan.fakes.stoppable_terminals import StoppableTerminals
from dan.ports.hc_core import HcCore


class FakeHcCore(HcCore):
    def __init__(self, terminals: Mapping[str, StoppableTerminals] | None = None) -> None:
        self.running: set[str] = set()
        self._terminals = terminals if terminals is not None else {}
        self._stopped: set[str] = set()

    def ensure(self, session: str) -> bool:
        absent = session not in self.running
        if session in self._stopped and session in self._terminals:
            self._terminals[session].restart()
        self._stopped.discard(session)
        self.running.add(session)
        return absent

    def stop(self, session: str) -> None:
        self.running.discard(session)
        if session in self._terminals:
            self._terminals[session].down()
            self._stopped.add(session)
