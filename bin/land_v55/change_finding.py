from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def change_finding(team: Team, a) -> None:
    """finding under [land] v55: a finding on a published change (a.feature, its ID or a unique prefix), filed as
    <change ID>#<n> in findings/<change ID>.json and sent on by route_finding, which names its routes; stdout is its
    id. On a ccjin team it carries finding_receipt's "receipt" (a receipt id, none, or null when not given).
    --same-as adds the filer to a finding already filed on the change instead."""
    me = host.os.environ.get("CODETEAM_SESSION") or host.die("set CODETEAM_SESSION to your session name")
    if a.wo:
        host.die("v5.5 findings name the change, not work orders: drop --wo")
    row = host.published_change(team, a.feature) or host.die(f"{a.feature}: not a published change")
    change = row["change_id"]
    if a.same_as:
        host.agree_finding(team, change, a.same_as, me)
        return
    _check_fields(team, a)
    receipt = host.finding_receipt(team, a)
    finding, = host.append_findings(team, change, lambda items: [{
        "id": f"{change}#{len(items) + 1}", "time": host.now(), "by": me, "also": [], "feature": change,
        "change_id": change, "commit": row["commit"], "wos": [], "zone": a.zone, "where": a.where,
        "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs, **receipt, "state": "open",
        "fixed_by": None, "closed": None, "reason": None}])
    host.route_finding(team, finding, me)
    print(finding["id"])


def _check_fields(team: Team, a) -> None:
    """Die naming every field a new finding lacks, or on a zone that is neither the team's nor orc."""
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if missing:
        host.die("finding needs " + ", ".join(f"--{k}" for k in missing))
    if a.zone not in team.zones and a.zone != "orc":
        host.die(f"unknown zone {a.zone}")
