from dan.model.team import Session
from dan.team.team import Team


def name_seats(team: Team, name: str) -> list[Session]:
    seat = team.session(name)
    if seat is None:
        return []
    if seat.key == name:
        return [seat]
    seats = team.answering(name)
    return seats if len(seats) > 1 else [seat]
