from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from dan.ports.files import Files
from dan.team.read_tail import read_tail

from .last_mids import last_mids

if TYPE_CHECKING:
    from dan.transcripts.codex_turn import CodexTurn

_CODEX_OFF = ("idle /clear", "model switch", "API retry screen line", "hung and dead-helper checks",
              "background-task check", "agent check")
_ANSWER_OFF = ("first-prompt answer check", "finished-turn record", "API-error resume")
_END_OFF = ("turn-end tracking", "idle refresh")


def _name_off(rec, log, who, features):
    off = rec.get("codex_off") or []
    new = [feature for feature in features if feature not in off]
    if new:
        rec["codex_off"] = off + new
        for feature in new:
            log(f"{who}: {feature} is off for this Codex seat")


def _availability(rec, log, turn):
    missing = ["enqueue and typed prompt checks"]
    if turn is None:
        missing.append("turn reading")
    if turn is None or turn.answer_at is None:
        missing.extend(_ANSWER_OFF)
    if turn is None or turn.turn_end_at is None:
        missing.extend(_END_OFF)
    if rec.get("codex_off"):
        restored = set((*_ANSWER_OFF, *_END_OFF, "turn reading")).difference(missing)
        rec["codex_off"] = [name for name in rec["codex_off"] if name not in restored]
    who = Path(str(rec.get("session_dir") or "")).name or rec.get("sid", "Codex")
    _name_off(rec, log, who, missing)


@dataclass(frozen=True)
class TurnSource:
    rollout: str
    rec: dict
    log: Callable[[str], None]
    _turns: dict[int, CodexTurn | None] = field(default_factory=dict, init=False)

    @classmethod
    def for_seat(cls, files: Files, rec: dict, log: Callable[[str], None]) -> TurnSource | None:
        try:
            rollout = json.loads(files.read_text(Path(rec["session_dir"]) / ".thread.json"))["rollout"]
        except (OSError, ValueError, KeyError, TypeError):
            rollout = None
        if not isinstance(rollout, str) or not rollout:
            _availability(rec, log, None)
            return None
        return cls(rollout, rec, log)

    @staticmethod
    def tracked_refresh(rec: dict) -> bool:
        return not set(last_mids(rec)).isdisjoint(rec.get("refresh_mids") or ())

    def between_turns(self, files: Files) -> bool:
        turn = self.turn(files)
        if turn is None or turn.turn_end_at is None:
            return False
        return not self.tracked_refresh(self.rec) or turn.turn_end_at > self.rec["delivered_at"]

    @staticmethod
    def lines(files, source, tail=400_000):
        if not source or isinstance(source, TurnSource):
            return None
        return read_tail(files, source, tail)

    def turn(self, files: Files, tail: int = 400_000) -> CodexTurn | None:
        if tail not in self._turns:
            from dan.seat.read_codex_turn import read_codex_turn

            result = read_codex_turn(files, self.rollout, tail)
            _availability(self.rec, self.log, result)
            self._turns[tail] = result
        return self._turns[tail]

    def spend(self, files: Files) -> dict:
        turn = self.turn(files)
        if turn is None:
            return {}
        return {key: value for key, value in (("cost", turn.cost), ("quota", turn.quota)) if value is not None}

    @staticmethod
    def disabled(rt, s, rec) -> bool:
        if rec.get("harness") != "codex":
            return False
        _name_off(rec, rt.log, s.display, _CODEX_OFF)
        return True
