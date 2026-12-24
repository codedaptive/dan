"""Filing for landing reviews."""
from dan.landing.findings.store import change_finding
from dan.landing.folders.coordinators import zone_coordinator
from dan.landing.records.notices import finding_receipt
from dan.landing.review.batches import daily_fix_forward, docs_fix_forward
from dan.landing.review.routing import spec_doc
from dan.landing.shared.commands import die, now
from dan.paths.lane import safe
from dan.ports.landing import LandingPorts
from dan.review.findings import finding_holds, lane_review_features

from .findings import FindingsLock, agree_finding, load_findings, save_findings
from .records import feature_of, guard_name, landed_rec, load_feature, review_records
from .reviewed import recorded_pass, review_refusal


def finding_work_orders(team, feature: str, wos: list[str],
                        me: str | None = None, *, ports: LandingPorts) -> tuple[set[str], dict[str, dict]]:
    in_feature = {item["wo"] for item in load_feature(team, feature, ports=ports)["landed"]}
    in_feature.update(wo for wo in wos if (rec := landed_rec(team, wo, ports=ports)) and feature_of(rec) == feature)
    rows = review_records(team, ports=ports)
    pending = {wo: row for wo, row in rows.items() if row["state"] == "pending" and row.get("feature", wo) == feature}
    if me:
        # A lone work order the filer already passed at its tip, not yet landed: a finding on it is stored and routed
        # at once. A set member is not counted: a late finding on a set the filer owes no verdict in stays refused.
        in_feature.update(wo for wo, row in rows.items() if not row.get("with") and row.get("feature", wo) == feature
                          and recorded_pass(team, row, me, ports=ports))
        # A --with set lands in one step, and its Stage 3 request has the set's commits read together; each member's
        # review row names its partners in "with", so the set is read from the rows, not the queue. While the filer
        # still owes a verdict on one member, a finding may name any partner that row names, and that verdict sends
        # the whole set back (D390, Orc-Moot #4078: Kong found GLK's classifier wrong, finding refused it, and the
        # set landed).
        for row in rows.values():
            if row["state"] == "pending" and row["reviewers"].get(me) == "pending":
                pending.update({o["wo"]: rows[o["wo"]] for o in row.get("with", [])
                                if o["wo"] in rows and rows[o["wo"]].get("feature", o["wo"]) == feature})
    return in_feature | pending.keys(), pending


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
    guard = guard_name(team)
    to = zone_coordinator(team, "orc")
    recipient = zone_coordinator(team, a.zone)
    route = f"Route to {recipient} as a work order"
    if me == guard and a.kind != "security":
        to = recipient
        route = "Route as a work order"
    if a.kind == "security":
        route = ("It holds nothing (rule 12): the work it was found in lands and promotes as normal. Route to "
                 f"{recipient} as a fix-forward work order")
    team.notify(to, "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | work orders {', '.join(a.wo)} | sev {a.severity} {a.kind} | "
                f"{a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. {route}; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}. "
                f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")


def cmd_finding(team, a, *, ports: LandingPorts):
    """Hold Stage 3 findings until verdict. Route backlog, feature and security findings immediately.
    A security finding may name any order of its feature with a Stage 3 review row or a landed record.
    For other findings outside the backlog, review_refusal explains when a named work order already landed,
    was sent back or belongs to a set that holds its verdict.
    On a ccjin team it carries finding_receipt's "receipt" (a receipt id, none, or null when not given).
    Print the id. The v55 path uses a published change (change_finding)."""
    if team.v55:
        return change_finding(ports, team, a)
    me = ports.session or die(ports, "set CODETEAM_SESSION to your session name")
    in_feature, pending = finding_work_orders(team, a.feature, a.wo or [], me, ports=ports)
    backlog = backlog_finding(team, a, me, ports=ports)
    # validate_finding reports a missing --kind; until then an absent kind is not a security finding.
    security = getattr(a, "kind", None) == "security"
    if security:
        # Rule 12: a security finding is recorded and raised whatever the review state of the feature's work it names.
        rows = review_records(team, ports=ports)
        in_feature |= {wo for wo in a.wo or [] if (wo in rows and rows[wo].get("feature", wo) == a.feature)
                       or ((rec := landed_rec(team, wo, ports=ports)) and feature_of(rec) == a.feature)}
    # A work order outside the feature's review that is landed, sent back, or held by its set is refused by name.
    named = [] if backlog or security else [line for wo in a.wo or [] if wo not in in_feature
                                                        if (line := review_refusal(team, wo, ports=ports))]
    if named:
        die(ports, "; ".join(named))
    if not in_feature and not backlog:
        die(ports, f"feature {a.feature} has no work orders under review (codeteam-land {team.manifest} findings)"
            + lane_review_features(review_records(team, ports=ports), a.wo or [], a.feature))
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
        if backlog:
            _route_backlog_finding(team, a, fid, me, ports=ports)
        else:
            notify_finding(team, a, fid, me)
    print(fid)


def _route_backlog_finding(team, a, fid, me, *, ports: LandingPorts):
    """Spec v5.5 §9 step 7 for the v5.4 backlog review. Any finding on a .md under docs/design/ or rules/
    (spec_doc) stays its own fix-forward for the file's owner (notify_finding). Otherwise a comment finding joins
    the zone's docs-only work order, fix-forward/docs-<zone>.json (docs_fix_forward): the one that starts it sends
    one REQUEST to the guard (stderr instead, when the guard filed it), who cuts and lands that order, a later one
    no message. A severity 3 code finding joins the zone's fix-forward for the day (daily_fix_forward): the one
    that starts it sends one REQUEST naming the record, a later one no message. Every other finding goes to
    notify_finding."""
    if spec_doc(a.where) or a.kind == "security" or (a.kind != "comment" and a.severity != 3):
        return notify_finding(team, a, fid, me)
    m = f"codeteam-land {team.manifest}"
    if a.kind == "comment":
        return docs_fix_forward(ports, team, a, fid, me, f"work orders {', '.join(a.wo)}",
                                "cuts it, fixes its findings with comment-integrity and lands it: "
                                f"{m} land <wo> --fixes <id> for each id in that record")
    daily_fix_forward(ports, team, a, fid, me, f"work orders {', '.join(a.wo)}",
                      f"Route as a work order; it lands with {m} land <wo> --fixes <id> for each id in that record")
