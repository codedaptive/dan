from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session
from dan.ports.scheduler import Screen
from dan.screen.codex_screen import CodexScreen

from .codex_seat import codex_seat

if TYPE_CHECKING:
    from .runtime import Runtime


def screen_for_seat(rt: Runtime, s: Session) -> Screen:
    return CodexScreen(rt.ports.screen) if codex_seat(rt, s.key) else rt.ports.screen
