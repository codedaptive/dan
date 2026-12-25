"""Runtime.seat_events: this tick's terminal events for the team."""
from dan.model.terminal_event import TerminalEvent


def seat_events(self) -> list[TerminalEvent]:
    """One `missed` event, so each seat's terminal is read with `get`."""
    return [TerminalEvent(0, "missed")]
