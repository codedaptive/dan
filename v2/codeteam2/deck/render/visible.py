"""The sessions the cursor moves over."""
from ._teams import _teams


def visible(snap: dict, team_filter: str | None = None) -> list:
    """(id, team, session) in snapshot order for the cursor, excluding HALTED teams so it cannot select
    a session without a team box."""
    return [(f"{t.get('name')}/{s.get('key')}", t, s) for t in _teams(snap, team_filter)
            if t.get("state") != "HALTED" for s in t.get("sessions") or []]
