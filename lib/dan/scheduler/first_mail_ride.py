from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.mail import RUNTIME

from .codex_launch_thread import codex_launch_thread
from .codex_seat import codex_seat
from .wakes import wakes

if TYPE_CHECKING:
    from .runtime import Runtime


def first_mail_ride(rt: Runtime, row: dict, rec: dict, first_due: dict[str, bool]) -> bool:
    """Whether this quiet message only rides along when a fresh Codex seat's first bundle is picked.
    first_due holds each seat's answer for one tick."""
    if row["ride"] or row["kind"] == RUNTIME or wakes(row, rec):
        return False
    key = row["target"]
    if key not in first_due:
        first_due[key] = codex_seat(rt, key) and codex_launch_thread(rt, key, rec)[2]
    return first_due[key]
