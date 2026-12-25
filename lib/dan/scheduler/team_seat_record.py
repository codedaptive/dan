from __future__ import annotations

from typing import TYPE_CHECKING

from dan.ports.seat_record import SeatRecord

from .recorded_address import recorded_address

if TYPE_CHECKING:
    from dan.team.team import Team


class TeamSeatRecord(SeatRecord):
    def __init__(self, team: Team) -> None:
        self.team = team

    def live_address(self, seat: str) -> str | None:
        for session in self.team.sessions():
            if session.agent == seat:
                return recorded_address(self.team.load_state().get(session.key, {}))
        return None
