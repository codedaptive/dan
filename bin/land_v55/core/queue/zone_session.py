# zone_session: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def zone_session(team, zone: str) -> str:
    """The session that takes a zone's work: the orchestrator for "orc", else the zone's coordinator (R-26)."""
    return team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}"
