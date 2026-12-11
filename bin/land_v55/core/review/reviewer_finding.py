# reviewer_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def reviewer_finding(finding: dict, wo: str, reviewers: Iterable[str]) -> bool:
    return wo in finding.get("wos", []) and any(
        finding.get("by") == reviewer or reviewer in finding.get("also", []) for reviewer in reviewers)
