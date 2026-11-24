# fix_answered: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def fix_answered(team: Team, finding: dict, rec: dict, members: list[dict]) -> bool:
    """A work order of the landing set that names the finding with --fixes has its own commit made after the finding.
    A --with partner's commit counts only where the finding's reviewers are Stage 3 reviewers, who see the partner's
    commits with the set (D365, Orc-Aimodel #4009: a test fix carried in data's work order, tests/ being data's wall)."""
    try:
        when = dt.datetime.fromisoformat(finding["time"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return False
    for member in members:
        if finding["id"] not in (member.get("fixes") or []):
            continue
        commits = own_commits(team, member["tip"], [m["tip"] for m in members if m["wo"] != member["wo"]], [])
        later = [c for c, t in commit_times(team, commits).items() if t > when]
        if not later:
            continue
        if member["wo"] == rec["wo"]:
            return True
        reviewers = set(stage3_reviewers(team))
        if {finding.get("by"), *finding.get("also", [])} <= reviewers:
            return True
    return False
