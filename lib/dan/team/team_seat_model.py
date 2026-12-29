"""The model a seat runs on."""
from dan.model.team import Session

from .team_is_docs_seat import is_docs_seat


def seat_model(team, s: Session, model: str | None) -> str | None:
    """The docs seat takes `[land] docs_model`. Any other seat takes the team's lane_model or staff_model for its
    kind when set, else `model`."""
    if is_docs_seat(team, s):
        return (team.data.manifest.get("land") or {}).get("docs_model") or None
    if s.kind == "lane" and team.cfg.get("lane_model"):
        return team.cfg["lane_model"]
    if s.kind == "staff" and team.cfg.get("staff_model"):
        return team.cfg["staff_model"]
    return model
