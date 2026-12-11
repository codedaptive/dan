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

def _kind(what: str) -> dict:
    """{"kind": <tag>} for the first `Kind: <tag>` in what, else {}."""
    match = host.re.search(r"Kind:\s*([A-Za-z][A-Za-z0-9_-]*)", what)
    return {"kind": match.group(1)} if match else {}


def _sendable(a) -> list:
    """The findings left once comment findings (`Kind: comment`; SPEC v5.5 §26 step 7) are left out, each printed by
    its WHERE as left out; refuses (host.die, exit 5) when none is left."""
    kept = []
    for where, severity, what in a.finding:
        if _kind(what).get("kind") == "comment":
            print(f"left out {where}: a comment finding: it never sends work back; filed after publish with "
                  "`finding --kind comment`")
        else:
            kept.append((where, severity, what))
    if not kept:
        host.die(f"send-back {a.change}: every finding is a comment finding, which never sends work back; file each "
                 "after publish with `finding --kind comment`")
    return kept


def cmd_send_back(team, a):
    """Send a change's review findings back to the zone whose squash out is at its current commit (zone_at_commit;
    SPEC v5.5 §7.3): record them at the commit Kong read in sent-back/<change_id>.json, remove the zone's approval
    (drop_approval) so nothing lands until Kong approves again, and tell the zone's coordinator to fix them and squash
    again. Each finding is WHERE (path:line or path:line-line), SEVERITY (1, 2 or 3) and WHAT; all are checked before
    any library call. A finding whose WHAT carries `Kind: <tag>` is recorded with "kind": <tag> (_kind). Comment
    findings are left out (_sendable; SPEC v5.5 §26 step 7); with none left it refuses (exit 5) before any library call
    or write. The new round is the record's top level; an existing record's rounds are kept under "earlier" (_earlier).
    Under the approvals lock it refuses (exit 5) a change whose commit is already on base: nothing is recorded, the
    approval stays and nobody is told. The approval is dropped after the lock is released. A security finding is not
    sent back: it is filed after publish with finding --kind security."""
    host.require_v55("send-back", team)
    _check_findings(a)
    kept = _sendable(a)
    with host.jj_failures(f"send-back {a.change}"):
        change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change)
        if a.commit != current:
            host.die(f"send-back {a.change}: it is at {current}, not {a.commit}; review it again")
        zone = host.zone_at_commit(team, current, f"send-back {a.change}")
    path = team.dir / "sent-back" / f"{change_id}.json"
    findings = [{"where": where, "severity": int(severity), "what": what, **_kind(what)}
                for where, severity, what in kept]
    with host.approvals_lock(team):
        if host.commit_on_base(team, current, f"send-back {a.change}"):
            host.die(f"send-back {a.change}: {current} is published to {team.m.get('base', 'main')}; send-back does not "
                     "apply to a published change")
        earlier = _earlier(a, path)
        path.parent.mkdir(exist_ok=True)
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
