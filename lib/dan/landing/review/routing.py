"""route_finding: tell the designer of a filed finding on a published change (spec v5.5 §7 step 3)."""

from __future__ import annotations

import posixpath
from pathlib import Path

from dan.landing.queue.followups import designer_session
from dan.landing.review.batches import fix_batch
from dan.landing.shared.commands import now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def route_finding(ports: LandingPorts, team: Team, finding: dict, me: str) -> None:
    """Send the designer one NOTE naming the filed row `finding` (a finding on change finding["change_id"] at
    finding["commit"]), filed or rekinded by `me`; nothing is requested, queued or held. A rekinded row's NOTE names
    the old and new kind of its last rekind. A batched finding (_batch_record) has its record named in the NOTE. A
    finding of kind security is also reported to the orchestrator (rule 12), even when it is the designer. The caller
    must not hold FindingsLock: batching takes it (fix_batch)."""
    fid = finding["id"]
    about = f"change {finding['change_id']} at {finding['commit'][:12]}"
    record = _batch_record(ports, team, finding)
    rekinds = finding.get("rekinds")
    team.notify(
        designer_session(team),
        "NOTE",
        f"FINDING {fid} | zone {finding['zone']} | {about} | sev {finding['severity']} {finding['kind']} | "
        f"{finding['where']}: {finding['what']}"
        + (f" | belongs: {finding['belongs']}" if finding["belongs"] else "")
        + (f" | rekinded {rekinds[-1]['from']} -> {rekinds[-1]['to']}" if rekinds else "")
        + (f" | batched in {record}" if record else "")
        + f" | from {me}. Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.",
    )
    if finding["kind"] == "security":
        _report_security(team, finding, about, "Recorded open")


def _batch_record(ports: LandingPorts, team: Team, finding: dict) -> Path | None:
    """Add a comment finding to its zone's docs-only batch (fix-forward/docs-<zone>.json), or a severity 3 code
    finding to its zone's batch for the day (fix-forward/<zone>-<day>.json), and return the record's path. A security
    finding, one on a spec_doc and every other finding is never batched: None."""
    zone = finding["zone"]
    if finding["kind"] == "security" or spec_doc(finding["where"]):
        return None
    if finding["kind"] == "comment":
        return fix_batch(ports, team, f"docs-{zone}", {"zone": zone}, finding["id"])[1]
    if finding["severity"] != 3:
        return None
    day = now(ports)[:10]
    return fix_batch(ports, team, f"{zone}-{day}", {"zone": zone, "day": day}, finding["id"])[1]


def security_fix_forward(ports: LandingPorts, team: Team, finding: dict, about: str, fix: str) -> None:
    """Raise a tool's security finding on work orders under rule 12: it holds no work. One REQUEST to the zone's
    coordinator to open a fix-forward work order that goes up with `fix`, and, when that coordinator is not the
    orchestrator, one NOTE to the orchestrator that it is recorded open. `about` names what the finding is on; the
    finding's own record is left as it is."""
    coord = ports.zone_coordinator(team, finding["zone"])
    fid = finding["id"]
    team.notify(
        coord,
        "REQUEST",
        f"FIX-FORWARD {fid} | zone {finding['zone']} | {about} | sev {finding['severity']} security | "
        f"{finding['where']}: {finding['what']} | from {finding['by']}. "
        f"A security finding holds nothing (rule 12): open a fix-forward work order; it goes up with {fix}. "
        f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.",
    )
    if coord != seat_recipient(team.m, "orc"):
        _report_security(team, finding, about, f"Recorded open and sent to {coord} as a fix-forward")


def _report_security(team: Team, finding: dict, about: str, state: str) -> None:
    """The orchestrator's rule 12 NOTE on a security finding; `state` says where the finding stands."""
    team.notify(
        seat_recipient(team.m, "orc"),
        "NOTE",
        f"SECURITY {finding['id']} | zone {finding['zone']} | {about} | sev {finding['severity']} | "
        f"{finding['where']}: {finding['what']} | from {finding['by']}. {state}; it holds no work.",
    )


def spec_doc(where: str) -> bool:
    """Whether the path of where (<path>:<line>, the part before the first ':'), with its '.' and '..' parts
    resolved, is a .md under docs/design/ or rules/: a finding there never joins a batch."""
    path = posixpath.normpath(where.split(":", 1)[0])
    return path.startswith(("docs/design/", "rules/")) and path.endswith(".md")
