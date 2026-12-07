from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def held_zones(team: Team) -> set[str]:
    """The zones whose squash the waiting landing record (LANDING_FILE) names, each member's "zone"; none when there
    is no record. Read once before the moves, and again under each zone's landing-hold lock just before its rebase
    (hold_checked). The landing code removes or rewrites that record when it lets the squashes go."""
    rec = host.json_or_none(team.dir / host.LANDING_FILE)
    return {member.get("zone") for member in host.landing_members(rec)} - {None} if isinstance(rec, dict) else set()
