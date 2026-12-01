# cmd_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_finding(team, a):
    """Store Stage 3 findings silently until verdict; route backlog and feature findings, and every security finding
    (rule 12: it holds nothing), immediately. A backlog finding (v54-backlog-<zone>) is routed by
    _route_backlog_finding; every other one sends one REQUEST (notify_finding). A security finding may name any work
    order of its feature with a Stage 3 review row or a landed record. Except for a backlog or security finding, a
    --wo outside the feature's review that is landed, sent back or held by its set is refused with review_refusal's
    line.
    On a ccjin team it carries finding_receipt's "receipt" (a receipt id, none, or null when not given).
    stdout is the finding's id. Under [land] v55 a finding names a published change instead (change_finding)."""
    if team.v55:
        return change_finding(team, a)
    me = os.environ.get("CODETEAM_SESSION") or die("set CODETEAM_SESSION to your session name")
    in_feature, pending = finding_work_orders(team, a.feature, a.wo or [], me)
    backlog = backlog_finding(team, a, me)
    # validate_finding reports a missing --kind; until then an absent kind is not a security finding.
    security = getattr(a, "kind", None) == "security"
    if security:
        # Rule 12: a security finding is recorded and raised whatever the review state of the feature's work it names.
        rows = review_records(team)
        in_feature |= {wo for wo in a.wo or [] if (wo in rows and rows[wo].get("feature", wo) == a.feature)
                       or ((rec := landed_rec(team, wo)) and feature_of(rec) == a.feature)}
    # A work order outside the feature's review that is landed, sent back, or held by its set is refused by name.
    named = [] if backlog or security else [line for wo in a.wo or [] if wo not in in_feature
                                                        if (line := review_refusal(team, wo))]
    if named:
        die("; ".join(named))
    if not in_feature and not backlog:
        die(f"feature {a.feature} has no work orders under review (codeteam-land {team.manifest} findings)"
            + lane_review_features(review_records(team), a.wo or [], a.feature))
    if a.same_as:
        agree_finding(team, a.feature, a.same_as, me)
        return
    validate_finding(team, a, in_feature, backlog=backlog)
    receipt = finding_receipt(team, a)
    with FindingsLock(team):
        items = load_findings(team, a.feature)
        fid = f"{a.feature}#{len(items) + 1}"
        x = {"id": fid, "time": now(), "by": me, "also": [], "feature": a.feature, "wos": a.wo, "zone": a.zone,
             "where": a.where, "severity": a.severity, "kind": a.kind, "what": a.what, "belongs": a.belongs,
             **receipt, "state": "open", "fixed_by": None, "closed": None, "reason": None}
        items.append(x)
        save_findings(team, a.feature, items)
    if not held_for_verdict(a.wo, pending, x):
        (_route_backlog_finding if backlog else notify_finding)(team, a, fid, me)
    print(fid)


def _route_backlog_finding(team, a, fid, me):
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
        return docs_fix_forward(team, a, fid, me, f"work orders {', '.join(a.wo)}",
                                "cuts it, fixes its findings with comment-integrity and lands it: "
                                f"{m} land <wo> --fixes <id> for each id in that record")
    daily_fix_forward(team, a, fid, me, f"work orders {', '.join(a.wo)}",
                      f"Route as a work order; it lands with {m} land <wo> --fixes <id> for each id in that record")
