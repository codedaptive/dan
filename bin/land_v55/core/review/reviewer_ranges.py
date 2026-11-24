# reviewer_ranges: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def reviewer_ranges(team: Team, rec: dict, previous: dict, want: list[str],
                    members: list[dict] | None = None) -> dict[str, list[str]]:
    """Each reviewer's unseen commits of the work order. `members` is its landing set (itself alone by default)."""
    ranges = {}
    partner_tips = [m["tip"] for m in members or [] if m["wo"] != rec["wo"]]
    for reviewer in want:
        new = own_commits(team, rec["tip"], partner_tips, previous.get("seen", {}).get(reviewer, []))
        had_findings = previous.get("reviewers", {}).get(reviewer) == "findings"
        if had_findings and not new:
            new = commits_after_findings(team, rec, previous, reviewer, members)
        if not new:
            continue
        ranges[reviewer] = new
    return ranges
