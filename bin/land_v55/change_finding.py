from __future__ import annotations

import sys

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def change_finding(team: Team, a) -> None:
    """finding under [land] v55: a finding on a published change (a.feature, its ID or a unique prefix), filed as
    <change ID>#<n> in findings/<change ID>.json; stdout is its id. A severity 3 code finding (kind neither security
    nor comment) joins the zone's fix-forward for the day (fix_batch, record fix-forward/<zone>-<day>.json): the one
    that starts it sends one REQUEST to the zone's coordinator naming the record, to go up in one squash with
    --fixes for each id in it, and a later one is added to the record with no message. Every other finding sends one
    REQUEST to the zone's coordinator to fix it forward in the zone's next squash (squash --fixes, closed when that
    squash publishes). A finding of kind security is raised with security_fix_forward instead, which also tells the
    orchestrator when it is not the coordinator; it holds nothing (rule 12). --same-as adds the filer to a finding
    already filed on the change instead."""
    me = host.os.environ.get("CODETEAM_SESSION") or host.die("set CODETEAM_SESSION to your session name")
    if a.wo:
        host.die("v5.5 findings name the change, not work orders: drop --wo")
    row = host.published_change(team, a.feature) or host.die(f"{a.feature}: not a published change")
    change = row["change_id"]
    if a.same_as:
        host.agree_finding(team, change, a.same_as, me)
        return
    _check_fields(team, a)
    finding, = host.append_findings(team, change, lambda items: [{
        "id": f"{change}#{len(items) + 1}", "time": host.now(), "by": me, "also": [], "feature": change,
        "change_id": change, "commit": row["commit"], "wos": [], "zone": a.zone, "where": a.where,
        "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs, "state": "open",
        "fixed_by": None, "closed": None, "reason": None}])
    fid = finding["id"]
    m = f"codeteam-land {team.manifest}"
    about = f"change {change} at {row['commit'][:12]}"
    if a.kind == "security":
        host.security_fix_forward(team, finding, about, f"{m} squash {a.zone} --fixes {fid}")
    elif a.severity == 3 and a.kind != "comment":
        _daily_order(team, a, fid, about, me)
    else:
        team.notify(host.zone_coordinator(team, a.zone), "REQUEST",
                    f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev {a.severity} "
                    f"{a.kind} | {a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                    f" | from {me}. A request for a lead; the fix goes up in the zone's next squash: {m} squash "
                    f"{a.zone} --fixes {fid}. Not real: {m} finding-drop {fid} --reason <why>.")
    print(fid)


def _daily_order(team: Team, a, fid: str, about: str, me: str) -> None:
    """Add severity 3 finding fid to its zone's fix-forward for today; one REQUEST to the coordinator when fid starts
    it, else one stderr line naming the record."""
    day = host.now()[:10]
    starts, record = host.fix_batch(team, f"{a.zone}-{day}", {"zone": a.zone, "day": day}, fid)
    if not starts:
        print(f"{fid}: joins the fix-forward in {record}", file=sys.stderr)
        return
    m = f"codeteam-land {team.manifest}"
    team.notify(host.zone_coordinator(team, a.zone), "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev 3 {a.kind} | {a.where}: {a.what}"
                + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. This is the zone's severity 3 fix-forward for {day}: every later severity 3 code "
                f"finding in {a.zone} that day joins it in {record}. A request for a lead; it goes up in one squash: "
                f"{m} squash {a.zone} --fixes <id> for each id in that record. "
                f"Not real: {m} finding-drop {fid} --reason <why>.")


def _check_fields(team: Team, a) -> None:
    """Die naming every field a new finding lacks, or on a zone that is neither the team's nor orc."""
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if missing:
        host.die("finding needs " + ", ".join(f"--{k}" for k in missing))
    if a.zone not in team.zones and a.zone != "orc":
        host.die(f"unknown zone {a.zone}")
