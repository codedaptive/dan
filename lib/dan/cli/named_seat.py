from dan.model.team import Session
from dan.team.team import Team

from .shared_seat_name import SharedSeatName


def named_seat(team: Team, name: str) -> Session | None:
    seat = team.session(name)
    if seat is None or seat.key == name:
        return seat
    seats = team.answering(name)
    if len(seats) > 1:
        raise SharedSeatName(name, tuple(seat.key for seat in seats))
    return seat
