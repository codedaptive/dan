from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def new_change_finding(team: Team, row: dict, zone: str, where: str, severity, kind: str, what: str,
                       belongs: str | None, by: str) -> dict:
    """File one open finding on a published change (row: its change_id and commit) as <change ID>#<n> in
    findings/<change ID>.json through append_findings, and return it. Sends nothing: the caller routes it."""
    change = row["change_id"]
    finding, = host.append_findings(team, change, lambda items: [{
        "id": f"{change}#{len(items) + 1}", "time": host.now(), "by": by, "also": [], "feature": change,
        "change_id": change, "commit": row["commit"], "wos": [], "zone": zone, "where": where,
        "severity": severity, "kind": kind, "what": what, "belongs": belongs, "state": "open",
        "fixed_by": None, "closed": None, "reason": None}])
    return finding
