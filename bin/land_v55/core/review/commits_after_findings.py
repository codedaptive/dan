# commits_after_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def commits_after_findings(team: Team, rec: dict, previous: dict, reviewer: str,
                           members: list[dict] | None) -> list[str]:
    """The commits a reviewer whose findings sent rec back sees again when it has seen every commit since: [] when
    nothing holds rec any more; dies (GATE) while a finding that holds is open with no fix committed after it."""
    found = open_holding_findings(team, rec["wo"])
    if not found:
        return []
    if previous.get("tip") and previous["tip"] != rec["tip"]:
        # Only a merge since the findings (wo-pull brought promoted work that fixes them): the reviewer sees the work
        # order's own commits again at the new tip (Orc-Moot #3871).
        new = own_commits(team, rec["tip"], [m["tip"] for m in members or [] if m["wo"] != rec["wo"]], [])
        if new:
            return new
    # A finding the set claims with --fixes and answered with a later commit holds nothing: the reviewer has seen this
    # work order's commits, and reviews a partner's with the set (D365, Orc-Aimodel #4009).
    ids = [f["id"] for f in found if not fix_answered(team, f, rec, members or [rec])]
    if ids:
        die(f"{rec['wo']}: nothing committed since findings by {reviewer}: {', '.join(ids)}. A fix committed "
            "after a finding, in this work order or a --with partner, counts when land names it with --fixes", GATE)
    return []
