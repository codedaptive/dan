# cleanup_landing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cleanup_landing(team: Team, rec: dict, tip: str) -> None:
    """Delete the landed member's branch only while it points at tip (the queued tip that landed), then its tree."""
    lane_cleanup_landing(team, rec, tip, git=git, branch_head=lane_branch_head, session_of=zone_session, now=now)
