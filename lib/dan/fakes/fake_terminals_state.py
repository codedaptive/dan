from __future__ import annotations
from collections.abc import Callable

from dan.model.terminal import Terminal


class FakeTerminalsState:
    def set_screen(self, terminal: str, text: str, machine: str | None = None) -> None:
        self._screens[self.get(terminal, machine).address] = text

    def set_input(self, hook: Callable[[str, str], None] | None) -> None:
        self._input = hook

    def list_all(self, labels: dict[str, str] | None = None, machine: str | None = None) -> list[Terminal]:
        prefix = self._scope(machine)
        return [t for t in self._terms.values() if t.address.startswith(prefix)
                and (labels or {}).items() <= t.labels.items()]
