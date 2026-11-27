from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def _check_findings(a) -> None:
    """Refuse (host.die) the first finding whose WHERE is not path:line or path:line-line, or whose SEVERITY is not
    1, 2 or 3, checking each finding's WHERE before its SEVERITY, in the order given."""
    for where, severity, _ in a.finding:
        if not host.re.fullmatch(r"\S+:\d+(-\d+)?", where):
            host.die(f"send-back {a.change}: finding place {where!r} is not <path>:<line> or <path>:<line>-<line>")
        if severity not in ("1", "2", "3"):
            host.die(f"send-back {a.change}: finding severity {severity!r} is not 1, 2 or 3")


def _earlier(a, path) -> dict:
    """The rounds to keep under "earlier" when a change is sent back again: {} when nothing is at path, else the
    record's own earlier rounds followed by its top-level round, oldest first, with the top-level round's "dropped"
    carried so it stays dropped. Anything at path that sent_back_record rejects is refused (host.die) and left as it
    is."""
    if not path.exists():
        return {}
    old = host.sent_back_record(path)
    if old is None:
        host.die(f"send-back {a.change}: {path} is not a sent-back record; move it aside and send back again")
    return {"earlier": old.get("earlier", []) + [{
        "commit_id": old["commit_id"], "zone": old["zone"], "findings": old["findings"], "time": old.get("time"),
        "previous_approval": old.get("previous_approval"),
        **({"dropped": old["dropped"]} if "dropped" in old else {})}]}

def cmd_send_back(team, a):
    """Send a change's review findings back to the zone whose squash out is at its current commit (zone_at_commit;
    SPEC v5.5 §7.3): record them at the commit Kong read in sent-back/<change_id>.json, remove the zone's approval
    (drop_approval) so nothing lands until Kong approves again,
    and tell the zone's coordinator to fix them and squash again. No fix work order is opened: the zone owns the fix
    (S-10). Each finding is WHERE (path:line or path:line-line), SEVERITY (1, 2 or 3) and WHAT; all are checked before
    any jj call. The new round is the record's top level; an existing record's rounds are kept under "earlier", oldest
    first (_earlier); anything at the record's path that is not a sent-back record is refused before any write.
    The commit check, the record and the approval's removal happen under the landing lock, which land-change and
    land-verdict hold, so a send-back waits for a running land-change or land-verdict and G8's recheck and its move of
    base happen wholly before or wholly after it; the coordinator is told once the lock is released.
    A security finding is not sent back: under rule 12 it is filed after publish with finding --kind security and
    holds nothing."""
    host.require_v55("send-back", team)
    _check_findings(a)
    cfg = host.jj_config(team)
    with host.Lock(team):
        with host.jj_failures(f"send-back {a.change}"):
            change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)
            if a.commit != current:
                host.die(f"send-back {a.change}: it is at {current}, not {a.commit}; review it again")
            zone = host.zone_at_commit(team, current, cfg, f"send-back {a.change}")
        path = team.dir / "sent-back" / f"{change_id}.json"
        earlier = _earlier(a, path)
        path.parent.mkdir(exist_ok=True)
        findings = [{"where": where, "severity": int(severity), "what": what} for where, severity, what in a.finding]
        host.save_record(path, {
            "change_id": change_id, "commit_id": current, "zone": zone, "findings": findings, "time": host.now(),
            "previous_approval": host.approved_commit(team, zone, current), **earlier})
        host.drop_approval(team, zone, current)
    listed = "; ".join(f"{f['where']} severity {f['severity']}: {f['what']}" for f in findings)
    recipient = host.zone_coordinator(team, zone)
    team.notify(recipient, "REQUEST",
                f"{change_id} at {current} sent back with {len(findings)} findings: {listed}. Nothing lands until Kong "
                f"approves it again: fix them, squash again and send Kong {change_id} again (he re-reviews only what "
                "changed since this review)")
    print(f"sent back {change_id} {current} to {recipient}: {len(findings)} findings")
