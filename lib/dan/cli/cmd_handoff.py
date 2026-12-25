from argparse import Namespace

from dan.model.handoff import Handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.cli import CommandPorts
from dan.team.team import Team
from dan.timefmt.stamp import Stamp, stamp

from .memory_access_check import memory_access_check
from .memory_caller import memory_caller
from .name_seats import name_seats
from .named_seat import named_seat
from .shared_seat_name import SharedSeatName


def _gate_target(team: Team, key: str, caller: str | None) -> str:
    seats = name_seats(team, key)
    if not seats:
        return key
    if len(seats) > 1:
        return next(seat.key for seat in seats if seat.key != caller)
    return seats[0].key


def cmd_handoff(ports: CommandPorts, team: Team, rt: object, a: Namespace) -> None:
    caller = memory_caller(ports, team, "handoff")
    try:
        if a.read is None:
            memory_access_check(ports, "handoff", "handoff", "read-write")
            team.memory.write_handoff(Handoff(caller, stamp(ports.clock.now(), Stamp.UTC), a.text))
            return
        if caller is None:
            memory_access_check(ports, "handoff", "handoff", "read")
        key = a.read or caller
        target = _gate_target(team, key, caller)
        memory_access_check(ports, "handoff", "handoff", "read", target=None if target == caller else target)
        seat = named_seat(team, key)
        if seat is None:
            raise SystemExit(f"codeteam2 handoff: no session named {key} in team {team.manifest}.")
        handoff = team.memory.handoff(seat.key)
        ports.out(handoff.text if handoff is not None else f"No handoff for {seat.display}.")
    except SharedSeatName as error:
        raise SystemExit(f"codeteam2 handoff: {key} is the name of seats {' and '.join(error.keys)}; "
                         "nothing was read or written.") from error
    except TeamMemoryError as error:
        raise SystemExit(f"codeteam2 handoff: {error}") from error
