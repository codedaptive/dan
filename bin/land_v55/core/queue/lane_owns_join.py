# lane_owns_join: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def lane_owns_join(team: Team, zone: str) -> str:
    """The lane's owns as the manifest gives them now, joined by ":" as a session's CODETEAM_OWNS is (bin/codeteam's
    launch script). unit_step_keys asks make for the key with it and the refusal's commands carry it, so both name the
    same owns."""
    return ":".join(lane_rec(team, zone).get("owns", []))
