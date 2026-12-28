from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session
from dan.team.seat_codex_home import seat_codex_home

from .codex_seat import codex_seat
from .codex_turn import CodexTurn
from .prepare_point import launch_context
from .read_codex_turn import read_codex_turn

if TYPE_CHECKING:
    from .runtime import Runtime


def seat_turn(rt: Runtime, s: Session, rec: dict) -> CodexTurn | None:
    sid = rec.get("sid")
    if not (sid and codex_seat(rt, s.key)):
        return None
    child_env = rt.ports.child_env()
    env = {**child_env, **launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")}
    home = seat_codex_home(rt.files, rt.clock, rt, child_env.get("HOME"), s, rec, env, rt.files.expanduser)
    if home is None:
        return None
    pattern = home / "sessions/*/*/*" / f"rollout-*-{sid}.jsonl"
    hits = sorted(rt.files.glob(str(pattern)), key=lambda path: rt.files.info(path).mtime)
    return read_codex_turn(rt.files, str(hits[-1])) if hits else None
