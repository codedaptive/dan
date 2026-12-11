# verdict_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def verdict_findings(team: Team, wo: str, reviewer: str, since: str) -> list[dict]:
    """The findings the reviewer filed on wo since the review was requested that send it back: not dropped, and not
    a security finding, which holds nothing (rule 12, D552)."""
    return [f for f in all_findings(team) if reviewer_finding(f, wo, [reviewer]) and finding_holds(f)
            and f["state"] != "dropped" and f["time"] >= since]
