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

        def __init__(self, code: str, pane: str) -> None:
            super().__init__(code)
            self.pane = pane

    herdr: _PaneTyping
    clock: Clock

    @staticmethod
    def composer_ready(screen: Screen, text: str | None) -> bool:
        """True when text shows Codex's empty composer, its placeholder visible, over the active shortcuts footer."""
        if text is None or screen.draft(text) != "":
            return False
        line, below = CodexPaneTransport._composer(screen, text)
        return line == "› Ask Codex to do anything" and "? for shortcuts" in below and "enter open" not in below

    @staticmethod
    def exit_ready(screen: Screen, text: str | None) -> bool:
        """True when text's composer holds exactly /exit and no Command Center under it would take the Enter."""
        if text is None or screen.draft(text) != "/exit":
            return False
        return "enter open" not in CodexPaneTransport._composer(screen, text)[1]

    @staticmethod
    def exit_pending(rec: dict, draft: str | None) -> bool:
        """True while draft is the /exit typed for this start whose Enter was refused. Any other draft, the empty
        one included, or another start ends that pending exit; a screen with no composer leaves it."""
        pending = rec.get("exit_pending")
        if not pending:
            return False
        if pending["start"] == rec.get("starting_at") and draft in ("/exit", None):
            return draft == "/exit"
        del rec["exit_pending"]
        return False

    @staticmethod
    def _composer(screen: Screen, text: str) -> tuple[str, str]:
        lines = [screen.plain(line).strip() for line in text.splitlines()]
        at = max(i for i, line in enumerate(lines) if line.startswith("›"))
        return lines[at], "\n".join(lines[at + 1:])

    def deliver(self, agent_name: str, text: str) -> None:
        try:
            pane = self.herdr.agent_type(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)
        self.clock.sleep(1)
        self.press_enter(pane)

    def send_exit(self, agent_name: str, pane: str | None) -> None:
        """Types /exit into the seat's pane; with pane, which already holds it, presses only its Enter."""
        if pane:
            self.press_enter(pane)
        else:
            self.deliver(agent_name, "/exit")

    def press_enter(self, pane: str) -> None:
        try:
            self.herdr.agent_send_keys(pane, "enter", by_pane=True)
        except HerdrError as e:
            raise self.EnterRefused(e.code, pane)
