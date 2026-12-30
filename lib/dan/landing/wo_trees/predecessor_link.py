from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def predecessor_link(ports: LandingPorts, team: Team, predecessor: str, root: str, record: dict | None) -> dict:
    """The predecessor's attempt_of as a fact, or nothing when it is not established: None for the root, else the link
    of record, its work order record, else the one order whose rejection under root was consumed by predecessor."""
    if predecessor == root:
        return {"attempt_of": None}
    if record and "attempt_of" in record:
        return {"attempt_of": record["attempt_of"]}
    history = getattr(ports.rejection_history, "history", None)
    rejections = history(root, team_root=team.root) if history else ()
    earlier = {item.order for item in rejections
               if ports.rejection_history.entry(root, item.submission_id,
                                                team_root=team.root).consumed_by == predecessor}
    return {"attempt_of": earlier.pop()} if len(earlier) == 1 else {}
