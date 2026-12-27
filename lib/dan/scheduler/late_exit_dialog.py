from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import TerminalError
from dan.model.team import Session

from .constants import STOP_GRACE_S
from .recorded_address import recorded_address

if TYPE_CHECKING:
    from .runtime import Runtime


def late_exit_dialog(rt: Runtime, sessions: dict[str, Session], status: dict[str, str], st: dict, now: float) -> None:
    if rt.terminals is None:
        return
    for k, s in sessions.items():
        if status.get(k, "absent") in ("absent", "blocked"):
            continue
        rec = st.get(k, {})
        if not _read_due(rec, now):
            continue
        address = recorded_address(rec)
        if address is None:
            continue
        rec["late_dialog_read"] = rec["stopping_at"]
        try:
            text = rt.terminals.read(address, lines=20)
            if rt.ports.screen.exit_dialog(text):
                rt.confirm_exit(s, st, text)
        except TerminalError as e:
            rt.log(f"confirm exit {s.display}: {e}")


def _read_due(rec: dict, now: float) -> bool:
    stopping_at = rec.get("stopping_at")
    if not stopping_at or rec.get("exit_confirmed") or rec.get("late_dialog_read") == stopping_at:
        return False
    return now - stopping_at >= STOP_GRACE_S
