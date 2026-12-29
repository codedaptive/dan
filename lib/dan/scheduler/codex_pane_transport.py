from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dan.model.errors import HerdrError, Refused
from dan.ports.clock import Clock


class _PaneTyping(Protocol):
    def agent_type(self, target: str, text: str) -> str: ...

    def agent_send_keys(self, target: str, *keys: str, by_pane: bool = False) -> None: ...


@dataclass(frozen=True)
class CodexPaneTransport:
    """Types text into a Codex seat's pane and presses Enter a second later."""

    herdr: _PaneTyping
    clock: Clock

    def deliver(self, agent_name: str, text: str) -> None:
        try:
            pane = self.herdr.agent_type(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)
        self.clock.sleep(1)
        self.herdr.agent_send_keys(pane, "enter", by_pane=True)
