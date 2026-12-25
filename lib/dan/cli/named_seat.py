from dan.model.team import Session
from dan.team.team import Team

from .name_seats import name_seats
from .shared_seat_name import SharedSeatName


def named_seat(team: Team, name: str) -> Session | None:
    seats = name_seats(team, name)
    if len(seats) > 1:
        raise SharedSeatName(name, tuple(seat.key for seat in seats))
    return seats[0] if seats else None
