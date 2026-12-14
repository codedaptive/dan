from __future__ import annotations

host: object


def zone_coordinator(team: Team, zone: str) -> str:
    """The session that gets a zone's mail: the orchestrator for orc and for a `docs:<request>` key (the docs seat
    works as orc), Coord-<zone> for every other zone."""
    return team.c("orchestrator", "orc") if zone == "orc" or zone.startswith("docs:") else f"Coord-{zone}"
