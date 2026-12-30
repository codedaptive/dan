from collections.abc import Callable
from typing import Protocol

from dan.ports.team import LandingTeam as Team


class FindingsPort(Protocol):
    def file(self, team: Team, key: str, build: Callable[[list[dict]], list[dict]]) -> list[dict]: ...

    def get(
        self, team: Team, key: str | None = None, *, open_only: bool = False, zone: str | None = None
    ) -> list[dict]: ...

    def tally(
        self, findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
        g2: list[dict] | tuple[dict, ...] = ()
    ) -> dict: ...
