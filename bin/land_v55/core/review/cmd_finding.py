# cmd_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_finding(team, a):
    """Store Stage 3 findings silently until verdict; route backlog and feature findings, and every security finding
    (rule 12: it holds nothing), immediately. Under [land] v55 a finding names a published change instead
    (change_finding)."""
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
        notify_finding(team, a, fid, me)
    print(fid)
