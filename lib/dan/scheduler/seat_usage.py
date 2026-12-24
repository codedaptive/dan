from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session

from .codex_seat import codex_seat
from .screen_for_seat import screen_for_seat
from .seat_turn import seat_turn
from .transcript_usage import transcript_usage

if TYPE_CHECKING:
    from .runtime import Runtime


def seat_usage(rt: Runtime, s: Session, rec: dict) -> tuple[int, float | None] | None:
    if not codex_seat(rt, s.key):
        path = rt.transcript(rec)
        if not path:
            return None
        _, ctx, prompt = transcript_usage(rt.files, path)
        return ctx, prompt
    text = rt.screen(s)
    compaction = getattr(screen_for_seat(rt, s), "compaction", None)
    if text and compaction and compaction(text):
        return None
    turn = seat_turn(rt, s, rec)
    return (turn.ctx, turn.prompt) if turn else None
