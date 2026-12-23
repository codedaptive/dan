from typing import Protocol

from dan.model.team import Session


class HookTeam(Protocol):
    def session(self, key: str, /) -> Session | None: ...
