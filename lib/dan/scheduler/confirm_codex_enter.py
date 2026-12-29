"""Settle typed mail that Codex's own files show it took, with no key press."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session

from .codex_enter_submitted import codex_enter_submitted
from .settle_codex_enter import settle_codex_enter

if TYPE_CHECKING:
    from .runtime import Runtime


def confirm_codex_enter(rt: Runtime, s: Session, rec: dict, typed: dict) -> bool:
    if not codex_enter_submitted(rt, s, typed):
        return False
    settle_codex_enter(rt, s, rec, typed, "delivered: Codex took its typed text")
    rec["awaiting_turn"] = False
    return True
