"""In-memory HookTeam seeded with sessions."""
from collections.abc import Iterable

from dan.model.team import Session


class FakeHookTeam:
    def __init__(self, sessions: Iterable[Session] = ()) -> None:
        self._sessions = tuple(sessions)

    def session(self, name: str, /) -> Session | None:
        for seat in self._sessions:
            if seat.answers(name):
                return seat
        return None
