from dan.model.session_key import session_key
from dan.ports.cli import CommandPorts
from dan.team.team import Team

from .named_seat import named_seat
from .shared_seat_name import SharedSeatName


def memory_caller(ports: CommandPorts, team: Team, verb: str) -> str | None:
    key = session_key(ports.env)
    if not key:
        return None
    try:
        session = named_seat(team, key)
    except SharedSeatName as error:
        raise SystemExit(f"codeteam2 {verb}: CODETEAM_SESSION={key} is the name of seats "
                         f"{' and '.join(error.keys)}; nothing was read or written.") from error
    if session is None:
        raise SystemExit(f"codeteam2 {verb}: CODETEAM_SESSION={key} names no session of team "
                         f"{team.manifest}; nothing was read or written.")
    return session.key
