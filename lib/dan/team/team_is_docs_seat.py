"""Whether a session is the team's docs seat."""
from dan.manifest.seats import loop_seat_name
from dan.model.team import Session


def is_docs_seat(team, s: Session) -> bool:
    return s.kind == "staff" and loop_seat_name(team.data.manifest or {}, "docs").lower() in (
        s.key.lower(), s.display.lower(), s.agent.lower()
    )
