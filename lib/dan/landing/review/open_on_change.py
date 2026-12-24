from collections.abc import Iterable


def _matches(finding: dict, changes: set[str], commits: set[str], wos: set[str]) -> bool:
    return (
        finding.get("commit") in commits
        or not commits.isdisjoint(finding.get("commits", ()))
        or finding.get("change_id") in changes
        or not wos.isdisjoint(finding.get("wos", ()))
        or finding.get("feature") in changes
    )


def open_on_change(findings: Iterable[dict], changes: set[str], commits: set[str], wos: set[str]) -> list[dict]:
    return [f for f in findings if f.get("state") == "open" and _matches(f, changes, commits, wos)]
