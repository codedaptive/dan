"""The native seats a tick must not start or deliver to, after running the model checks now due."""
from __future__ import annotations

from collections.abc import Mapping, Set
from typing import TYPE_CHECKING

from dan.model.scheduler import READY
from dan.model.team import Session
from dan.policy.turn_since_start import turn_since_start

from .native_first_turn import native_first_turn
from .native_stopped import native_stopped

if TYPE_CHECKING:
    from .runtime import Runtime


def native_held(rt: Runtime, sessions: Mapping[str, Session], status: Mapping[str, str], st: dict[str, dict],
                turn_ends: Set[str]) -> set[str]:
    """A running seat is held until its first turn's model is proven; an exited one stays held while its failed
    check bars it."""
    held = set()
    for key, s in sessions.items():
        rec = st.get(key, {})
        check = rec.get("native_model")
        if not check:
            continue
        here = status.get(key)
        ended = (key in turn_ends or here == "absent" and rec.get("first_turn_seen")
                 or turn_since_start(rec, rec.get("completion_seq"), rec.get("completion_term")))
        if check["passed"] is None and ended and here in (*READY, "absent"):
            native_first_turn(rt, s, rec)
        if here != "absent" and rec["native_model"]["passed"] is not True or native_stopped(rt, s, rec):
            held.add(key)
    return held
