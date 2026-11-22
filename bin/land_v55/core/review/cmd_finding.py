# cmd_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_finding(team, a):
    """Store Stage 3 findings silently until verdict; route backlog and feature findings, and every security finding
    (rule 12: it holds nothing), immediately. A backlog finding (v54-backlog-<zone>) is routed by
    _route_backlog_finding; every other one sends one REQUEST (notify_finding). stdout is the finding's id. Under
    [land] v55 a finding names a published change instead (change_finding)."""
    if team.v55:
        return change_finding(team, a)
    me = os.environ.get("CODETEAM_SESSION") or die("set CODETEAM_SESSION to your session name")
    in_feature, pending = finding_work_orders(team, a.feature, a.wo or [], me)
    backlog = backlog_finding(team, a, me)
    if not in_feature and not backlog:
        die(f"feature {a.feature} has no work orders under review (codeteam-land {team.manifest} findings)"
            + lane_review_features(review_records(team), a.wo or [], a.feature))
    if a.same_as:
        agree_finding(team, a.feature, a.same_as, me)
        return
    validate_finding(team, a, in_feature, backlog=backlog)
    with FindingsLock(team):
        items = load_findings(team, a.feature)
        fid = f"{a.feature}#{len(items) + 1}"
        x = {"id": fid, "time": now(), "by": me, "also": [], "feature": a.feature, "wos": a.wo, "zone": a.zone,
             "where": a.where, "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs,
             "state": "open", "fixed_by": None, "closed": None, "reason": None}
        items.append(x)
        save_findings(team, a.feature, items)
    if not held_for_verdict(a.wo, pending, x):
        (_route_backlog_finding if backlog else notify_finding)(team, a, fid, me)
    print(fid)


def _route_backlog_finding(team, a, fid, me):
    """Spec v5.5 §9 step 7 for the v5.4 backlog review. A comment or doc finding joins the zone's docs-only work
    order, fix-forward/docs-<zone>.json, with no message (Kong cuts and lands it); one in a spec or rule .md
    (docs/design/, rules/) stays a fix-forward for the file's owner. A severity 3 code finding joins the zone's
    fix-forward for the day, fix-forward/<zone>-<day>.json: the one that starts it sends one REQUEST naming the
    record, a later one no message. Every other finding goes to notify_finding."""
    path = a.where.split(":", 1)[0]
    spec_doc = path.startswith(("docs/design/", "rules/")) and path.endswith(".md")
    if a.kind == "comment" and not spec_doc:
        _, record = fix_batch(team, f"docs-{a.zone}", {"zone": a.zone}, fid)
        print(f"{fid}: joins the docs-only work order in {record}", file=sys.stderr)
        return
    if a.severity != 3 or a.kind in ("security", "comment"):
        return notify_finding(team, a, fid, me)
    day = now()[:10]
    starts, record = fix_batch(team, f"{a.zone}-{day}", {"zone": a.zone, "day": day}, fid)
    if not starts:
        print(f"{fid}: joins the fix-forward in {record}", file=sys.stderr)
        return
    m = f"codeteam-land {team.manifest}"
    team.notify(zone_coordinator(team, a.zone), "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | work orders {', '.join(a.wo)} | sev 3 {a.kind} | "
                f"{a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. This is the zone's severity 3 fix-forward for {day}: every later severity 3 code "
                f"finding in {a.zone} that day joins it in {record}. Route as a work order; it lands with {m} land "
                f"<wo> --fixes <id> for each id in that record. Not real: {m} finding-drop {fid} --reason <why>.")
