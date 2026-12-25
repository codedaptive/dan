"""The status the loop acts on for what a seat's terminal reports."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.model.terminal_status import TerminalStatus


def seat_status(status: TerminalStatus | None) -> str:
    """The reported state; "unknown" when none is reported. A turn that ended on an error leaves the seat at its
    input box, so `error` is "idle"."""
    if status is None:
        return "unknown"
    return "idle" if status.state == "error" else status.state
