"""An event stream that can say it missed events, which FakeTerminals never does."""
from dan.model.terminal_event import TerminalEvent


class MissedEventStream:
    def __init__(self, stream):
        self.stream = stream
        self.pending = []

    @property
    def ended(self):
        return self.stream.ended

    def miss(self):
        self.pending.append(TerminalEvent(0, "missed"))

    def take(self, timeout: float = 0.0):
        events, self.pending = self.pending, []
        return events + self.stream.take(timeout)

    def close(self):
        self.stream.close()

    def __iter__(self):
        return self

    def __next__(self):
        return self.pending.pop(0) if self.pending else next(self.stream)
