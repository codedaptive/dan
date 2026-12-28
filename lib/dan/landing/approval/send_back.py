from __future__ import annotations

import re

import dan.landing.approval.accept as approval_accept
import dan.landing.approval.returns as approval_returns
import dan.landing.approval.storage as approval_storage
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.integration as landing_integration
import dan.landing.moves.locks as moves_locks
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.records.record_result import record_result
from dan.landing.records.result_at import result_at
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts


def _check_findings(ports: LandingPorts, a) -> None:
    """Refuse (die) the first finding whose WHERE is not path:line or path:line-line, or whose SEVERITY is not
    1, 2 or 3, checking each finding's WHERE before its SEVERITY, in the order given."""
    for where, severity, _ in a.finding:
        if not re.fullmatch(r"\S+:\d+(-\d+)?", where):
            die(ports, f"send-back {a.change}: finding place {where!r} is not <path>:<line> or <path>:<line>-<line>")
        if severity not in ("1", "2", "3"):
            die(ports, f"send-back {a.change}: finding severity {severity!r} is not 1, 2 or 3")


def _earlier(ports: LandingPorts, a, path) -> dict:
    """The rounds to keep under "earlier" when a change is sent back again: {} when nothing is at path, else the
    record's own earlier rounds followed by its top-level round, oldest first, with the top-level round's "dropped"
    carried so it stays dropped. Anything at path that sent_back_record rejects is refused (die) and left as it
    is."""
    if not ports.files.exists(path):
        return {}
    old = approval_returns.sent_back_record(ports, path)
    if old is None:
        die(ports, f"send-back {a.change}: {path} is not a sent-back record; move it aside and send back again")
    return {
        "earlier": old.get("earlier", [])
        + [
            {
                "commit_id": old["commit_id"],
                "zone": old["zone"],
                "findings": old["findings"],
                "time": old.get("time"),
                "previous_approval": old.get("previous_approval"),
                **({"dropped": old["dropped"]} if "dropped" in old else {}),
            }
        ]
    }


def _kind(what: str) -> dict:
    """{"kind": <tag>} for the first `Kind: <tag>` in what, else {}."""
    match = re.search(r"Kind:\s*([A-Za-z][A-Za-z0-9_-]*)", what)
    return {"kind": match.group(1)} if match else {}


def _sendable(ports: LandingPorts, a) -> list:
    """Before any library call, leave out comment and security findings, printing each WHERE and the command
    to file it after publish. Return the remaining findings or refuse (die, exit 5) if none remain."""
    kept = []
    for where, severity, what in a.finding:
        kind = _kind(what).get("kind")
        if kind in ("comment", "security"):
            ports.emit(
                f"left out {where}: a {kind} finding never sends work back; file after publish with "
                f"`finding --kind {kind}`"
            )
        else:
            kept.append((where, severity, what))
    if not kept:
        die(
            ports,
            f"send-back {a.change}: nothing to send back; file comment and security findings after publish "
            "with `finding --kind comment` or `finding --kind security`",
        )
    return kept


def cmd_send_back(ports: LandingPorts, team, a):
    """Send a change's review findings back to the zone whose squash out is at its current commit (zone_at_commit;
    SPEC v5.5 §7.3): record them at the commit Kong read in sent-back/<change_id>.json, remove the zone's approval
    (drop_approval) so nothing lands until Kong approves again, and tell the zone's coordinator to fix them and squash
    again. Each finding is WHERE (path:line or path:line-line), SEVERITY (1, 2 or 3) and WHAT. Before any library call
    or write, check all findings and leave out comment and security findings (_sendable). If none remain, refuse
    (exit 5) without dropping approval. For each kept finding, record the first `Kind: <tag>` in WHAT as "kind": <tag>.
    The new round is the record's top level; an existing record's rounds are kept under "earlier" (_earlier).
    Under the approvals lock it refuses (exit 5) a change whose commit is already on base: nothing is recorded, the
    approval stays and nobody is told. The approval is dropped after the lock is released."""
    require_landing(ports, "send-back", team)
    _check_findings(ports, a)
    kept = _sendable(ports, a)
    with jj_failures(ports, f"send-back {a.change}"):
        change_id, current = ports.history.resolve_revision(team.repo, a.change)
        if a.commit != current:
            die(ports, f"send-back {a.change}: it is at {current}, not {a.commit}; review it again")
        zone = landing_integration.zone_at_commit(ports, team, current, f"send-back {a.change}")
    path = team.dir / "sent-back" / f"{change_id}.json"
    findings = [
        {"where": where, "severity": int(severity), "what": what, **_kind(what)} for where, severity, what in kept
    ]
    with moves_locks.approvals_lock(ports, team):
        if approval_accept.commit_on_base(ports, team, current, f"send-back {a.change}"):
            die(
                ports,
                f"send-back {a.change}: {current} is published to {team.m.get('base', 'main')}; send-back does not "
                "apply to a published change",
            )
        earlier = _earlier(ports, a, path)
        previous = approval_storage.approved_commit(ports, team, zone, current)
        ports.files.ensure_folder(path.parent)
        save_record(
            ports,
            path,
            {
                "change_id": change_id,
                "commit_id": current,
                "zone": zone,
                "findings": findings,
                "time": now(ports),
                "previous_approval": previous,
                **earlier,
            },
        )
        prior = result_at(ports, team, zone, "approval", previous)
        record_result(
            ports, team, "approval", "fail", current, zone, "kong",
            [f"land/sent-back/{change_id}.json"], prior and prior["id"],
        )
    approval_storage.drop_approval(ports, team, zone, current)
    listed = "; ".join(f"{f['where']} severity {f['severity']}: {f['what']}" for f in findings)
    recipient = folders_coordinators.zone_coordinator(team, zone)
    team.notify(
        recipient,
        "REQUEST",
        f"{change_id} at {current} sent back with {len(findings)} findings: {listed}. Nothing lands until Kong "
        f"approves it again: fix them, squash again and send Kong {change_id} again (he re-reviews only what "
        "changed since this review)",
    )
    ports.emit(f"sent back {change_id} {current} to {recipient}: {len(findings)} findings")
