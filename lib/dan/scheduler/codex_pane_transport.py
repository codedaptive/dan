from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dan.model.errors import HerdrError, Refused
from dan.ports.clock import Clock
from dan.ports.scheduler import Screen


class _PaneTyping(Protocol):
    def agent_type(self, target: str, text: str) -> str: ...

    def agent_send_keys(self, target: str, *keys: str, by_pane: bool = False) -> None: ...


@dataclass(frozen=True)
class CodexPaneTransport:
    """Types text into a Codex seat's pane and presses Enter a second later."""

    class EnterRefused(Refused):
        """The text was typed into the pane, but Enter was not pressed."""

    herdr: _PaneTyping
    clock: Clock

    @staticmethod
    def composer_ready(screen: Screen, text: str | None) -> bool:
        """True when text shows Codex's empty composer, its placeholder visible, over the active shortcuts footer."""
        if text is None or screen.draft(text) != "":
            return False
        lines = [screen.plain(line).strip() for line in text.splitlines()]
        composer = max(i for i, line in enumerate(lines) if line.startswith("›"))
        below = "\n".join(lines[composer + 1:])
        return (lines[composer] == "› Ask Codex to do anything"
                and "? for shortcuts" in below and "enter open" not in below)

    def deliver(self, agent_name: str, text: str) -> None:
        try:
            pane = self.herdr.agent_type(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)
        self.clock.sleep(1)
        try:
            self.herdr.agent_send_keys(pane, "enter", by_pane=True)
        except HerdrError as e:
            raise self.EnterRefused(e.code)
