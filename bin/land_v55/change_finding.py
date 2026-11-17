from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def change_finding(team: Team, a) -> None:
    """finding under [land] v55: a finding on a published change (a.feature, its ID or a unique prefix), filed as
    <change ID>#<n> in findings/<change ID>.json, and one REQUEST to the zone's coordinator to fix it forward in the
    zone's next squash (squash --fixes, closed when that squash publishes). A finding of kind security is filed the
    same way and raised with security_fix_forward instead, which also tells the orchestrator when it is not the
    coordinator; it holds nothing (rule 12). --same-as adds the filer to a finding already filed on the change instead."""
    me = host.os.environ.get("CODETEAM_SESSION") or host.die("set CODETEAM_SESSION to your session name")
    if a.wo:
        host.die("v5.5 findings name the change, not work orders: drop --wo")
    row = host.published_change(team, a.feature) or host.die(f"{a.feature}: not a published change")
    change = row["change_id"]
    if a.same_as:
        host.agree_finding(team, change, a.same_as, me)
        return
    _check_fields(team, a)
    with host.FindingsLock(team):
        items = host.load_findings(team, change)
        fid = f"{change}#{len(items) + 1}"
        finding = {"id": fid, "time": host.now(), "by": me, "also": [], "feature": change, "change_id": change,
                   "commit": row["commit"], "wos": [], "zone": a.zone, "where": a.where, "severity": a.severity,
                   "kind": a.kind, "what": a.what, "belongs": a.belongs, "state": "open", "fixed_by": None,
                   "closed": None, "reason": None}
        items.append(finding)
        host.save_findings(team, change, items)
    m = f"codeteam-land {team.manifest}"
    if a.kind == "security":
        host.security_fix_forward(team, finding, f"change {change} at {row['commit'][:12]}",
                                  f"{m} squash {a.zone} --fixes {fid}")
    else:
        team.notify(host.zone_coordinator(team, a.zone), "REQUEST",
                    f"FIX-FORWARD {fid} | zone {a.zone} | change {change} at {row['commit'][:12]} | sev {a.severity} "
                    f"{a.kind} | {a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                    f" | from {me}. A request for a lead; the fix goes up in the zone's next squash: {m} squash "
                    f"{a.zone} --fixes {fid}. Not real: {m} finding-drop {fid} --reason <why>.")
    print(fid)


def _check_fields(team: Team, a) -> None:
    """Die naming every field a new finding lacks, or on a zone that is neither the team's nor orc."""
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if missing:
        host.die("finding needs " + ", ".join(f"--{k}" for k in missing))
    if a.zone not in team.zones and a.zone != "orc":
        host.die(f"unknown zone {a.zone}")
