from __future__ import annotations

from dan.model.errors import TerminalError
from dan.model.terminal_core import TerminalCore


class FakeTerminalsDown:
    _down = False

    def version(self) -> TerminalCore:
        if self._down:
            raise TerminalError("core_unreachable", "core stopped")
        return self._core.check()

    def down(self) -> None:
        self.stop()
        self._down = True

    def restart(self) -> None:
        self.stop()
        self._terms.clear()
        self._screens.clear()
        self._down = False
