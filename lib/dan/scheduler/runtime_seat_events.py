"""Runtime.seat_events: what the team's terminals did since the last call, from one stream kept open."""
from dan.model.terminal_event import TerminalEvent


def seat_events(self) -> list[TerminalEvent]:
    """The events since the last call; none when there are no terminals. A new stream does not tell what happened
    before it, so opening one adds a `missed` event, and a reader of `missed` lists the terminals or reads its own.
    An error leaves no stream, so the next call opens one."""
    if self.terminals is None:
        return []
    stream, self.seat_stream = self.seat_stream, None
    events = stream.take(0.0) if stream else []
    if stream is None or stream.ended:
        stream = self.terminals.events(labels={"dan.team": self.team.product})
        events.append(TerminalEvent(0, "missed"))
    self.seat_stream = stream
    return events + stream.take(0.0)
