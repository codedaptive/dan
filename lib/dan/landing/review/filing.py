"""Filing for landing reviews."""
from dan.landing.findings.store import change_finding
from dan.landing.records.notices import finding_receipt
from dan.landing.review.finding_detail import finding_detail
from dan.landing.review.routing import route_advisory
from dan.landing.shared.commands import die, now
from dan.paths.env_name import env_name
from dan.paths.lane import safe
from dan.ports.landing import LandingPorts
from dan.review.findings import finding_holds, lane_review_features

from .findings import FindingsLock, agree_finding, load_findings, save_findings
from .records import feature_of, guard_name, landed_rec, load_feature, review_records
from .reviewed import recorded_pass, review_refusal


def finding_work_orders(team, feature: str, wos: list[str], me: str, *,
                        ports: LandingPorts) -> tuple[set[str], dict[str, dict], bool]:
    landed = {item["wo"] for item in load_feature(team, feature, ports=ports)["landed"]}
    landed.update(wo for wo in wos if (rec := landed_rec(team, wo, ports=ports)) and feature_of(rec) == feature)
    rows = review_records(team, ports=ports)
    members = {wo: row for wo, row in rows.items() if row.get("feature", wo) == feature}
    pending = {wo: row for wo, row in members.items() if row["state"] == "pending"}
    passed = {wo for wo, row in members.items() if not row.get("with") and recorded_pass(team, row, me, ports=ports)}
    for row in rows.values():
        if row["state"] == "pending" and row["reviewers"].get(me) == "pending":
            pending.update({o["wo"]: members[o["wo"]] for o in row.get("with", []) if o["wo"] in members})
    return landed | passed | pending.keys(), pending, not landed.isdisjoint(wos)


def backlog_finding(team, a, me: str, *, ports: LandingPorts) -> bool:
    if not a.feature.startswith("v54-backlog-"):
        return False
    zone = a.feature.removeprefix("v54-backlog-")
    p = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
    if not ports.files.exists(p) or me != guard_name(team):
        return False
    if not a.wo:
        a.wo = []
    if not a.zone:
        a.zone = zone
    return True


def held_for_verdict(wos: list[str], pending: dict[str, dict], finding: dict) -> bool:
    """A finding on work orders all under Stage 3 review waits silently for the reviewer's verdict, which sends them
    back; a security finding never waits (rule 12, D552): it is raised to the orchestrator at once."""
    return bool(wos) and all(wo in pending for wo in wos) and finding_holds(finding)


def validate_finding(team, a, in_feature: set[str], *, backlog: bool = False, ports: LandingPorts) -> None:
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if not a.wo and not backlog:
        missing.append("wo")
    if missing:
        die(ports, "finding needs " + ", ".join(f"--{k}" for k in missing))
    bad = [w for w in a.wo if w not in in_feature]
    if bad:
        die(ports, f"{', '.join(bad)}: not landed work orders of feature {a.feature} ({', '.join(sorted(in_feature))}); "
            "every finding names the work orders it is about")
    if a.zone not in team.zones and a.zone != "orc":
        die(ports, f"unknown zone {a.zone}")


def notify_finding(team, a, fid: str, me: str) -> None:
    """Route an unheld Stage 3 finding on work that has not landed."""
    guard = guard_name(team)
    to = team.c("orchestrator", "orc")
    route = f"Route to Coord-{a.zone} as a work order"
    if me == guard and a.kind != "security":
        to = to if a.zone == "orc" else f"Coord-{a.zone}"
        route = "Route as a work order"
    if a.kind == "security":
        route = (f"It holds nothing (rule 12): the work it was found in lands and promotes as normal. Route to "
                 f"Coord-{a.zone} as a fix-forward work order")
    about = f"work orders {', '.join(a.wo)}"
    team.notify(to, "REQUEST",
                f"FIX-FORWARD {fid} | {finding_detail(a, about, me)} {route}; "
                f"it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}. "
                f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")


def cmd_finding(team, a, *, ports: LandingPorts):
    """Record a finding and print its id. Backlog and landed advisories go to the designer.
    Stage 3 findings wait for a verdict unless they concern security, which is raised immediately."""
    if team.v55:
        return change_finding(ports, team, a)
    me = ports.session or die(ports, f"set {env_name('CODETEAM_SESSION')} to your session name")
    wos = a.wo or []
    in_feature, pending, landed = finding_work_orders(team, a.feature, wos, me, ports=ports)
    backlog = backlog_finding(team, a, me, ports=ports)
    security = getattr(a, "kind", None) == "security"
    if security:
        rows = review_records(team, ports=ports)
        in_feature.update(wo for wo in wos if wo in rows and rows[wo].get("feature", wo) == a.feature)
    named = [] if backlog or security else [line for wo in wos if wo not in in_feature
                                           if (line := review_refusal(team, wo, ports=ports))]
    if named:
        die(ports, "; ".join(named))
    if not in_feature and not backlog:
        die(ports, f"feature {a.feature} has no work orders under review (codeteam-land {team.manifest} findings)"
            + lane_review_features(review_records(team, ports=ports), wos, a.feature))
    if a.same_as:
        agree_finding(team, a.feature, a.same_as, me, ports=ports)
        return
    validate_finding(team, a, in_feature, backlog=backlog, ports=ports)
    receipt = finding_receipt(ports, team, a)
    with FindingsLock(team, ports=ports):
        items = load_findings(team, a.feature, ports=ports)
        fid = f"{a.feature}#{len(items) + 1}"
        x = {"id": fid, "time": now(ports), "by": me, "also": [], "feature": a.feature, "wos": a.wo, "zone": a.zone,
             "where": a.where, "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs,
             **receipt, "state": "open", "fixed_by": None, "closed": None, "reason": None}
        items.append(x)
        save_findings(team, a.feature, items, ports=ports)
    if not held_for_verdict(a.wo, pending, x):
        if backlog or landed:
            _route_backlog_finding(team, a, fid, me, ports=ports)
        else:
            notify_finding(team, a, fid, me)
    print(fid)


def _route_backlog_finding(team, a, fid: str, me: str, *, ports: LandingPorts) -> None:
    """Route a backlog or landed advisory, naming its work orders and the land command it goes up with."""
    about = f"work orders {', '.join(a.wo)}" if a.wo else f"backlog {a.zone}"
    fix = f"codeteam-land {team.manifest} land <wo> --fixes {fid}"
    route_advisory(ports, team, dict(vars(a), id=fid, by=me), me, about, fix)
