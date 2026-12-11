from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_coordinator(team: Team, zone: str) -> str:
    """The session that gets a zone's mail: the orchestrator for orc, Coord-<zone> for every other zone."""
    return team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}"
