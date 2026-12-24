"""route_finding: send a filed finding on a published change to whoever fixes it (spec v5.5 §9 step 7)."""

from __future__ import annotations

import posixpath
from types import SimpleNamespace

from dan.landing.review.batches import daily_fix_forward, docs_fix_forward
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def route_finding(ports: LandingPorts, team: Team, finding: dict, me: str) -> None:
    """Route the filed row `finding` (a finding on change finding["change_id"] at finding["commit"]) as `me`. A
    comment finding joins the zone's docs-only work order (docs_fix_forward, record fix-forward/docs-<zone>.json): the
    one that starts it sends one REQUEST to the guard (stderr instead, when the guard filed it), who cuts a request
    folder for that order (wo-cut), fixes it there and joins it (join), for the zone coordinator's next squash to carry
    up with --fixes for each id in the record; a later one is added to the record with no message. A severity 3 code
    finding (kind neither security nor comment) joins the zone's fix-forward for the day (daily_fix_forward): the one
    that starts it sends one REQUEST to the zone's coordinator naming the record, to go up in one squash with --fixes
    for each id in it, and a later one is added to the record with no message. Any finding on a .md under docs/design/
    or rules/ (spec_doc), and every other finding, sends one REQUEST to the zone's coordinator to fix it forward in the
    zone's next squash (squash --fixes, closed when that squash publishes). A finding of kind security is raised with
    security_fix_forward instead, which also tells the orchestrator when it is not the coordinator; it holds nothing
    (rule 12). The caller must not hold FindingsLock: the batched routes take it (fix_batch)."""
    a = SimpleNamespace(**finding)
    fid = a.id
    m = f"codeteam-land {team.manifest}"
    about = f"change {a.change_id} at {a.commit[:12]}"
    if a.kind == "security":
        security_fix_forward(ports, team, finding, about, f"{m} squash {a.zone} --fixes {fid}")
    elif a.kind == "comment" and not spec_doc(a.where):
        docs_fix_forward(
            ports,
            team,
            a,
            fid,
            me,
            about,
            f"cuts a request folder for it with {m} wo-cut {a.zone} <wo> "
            '--goal "<goal>" --done "<done>", '
            "fixes its findings there with comment-integrity, commits them (ccwuji save) and runs "
            f"{m} join <wo>; the zone coordinator's next squash carries it up: {m} squash {a.zone} "
            f"--fixes {fid}, one --fixes for each id in that record",
        )
    elif a.severity == 3 and a.kind != "comment" and not spec_doc(a.where):
        daily_fix_forward(
            ports,
            team,
            a,
            fid,
            me,
            about,
            "A request for a lead; it goes up in one squash: "
            f"{m} squash {a.zone} --fixes <id> for each id in that record",
        )
    else:
        team.notify(
            ports.zone_coordinator(team, a.zone),
            "REQUEST",
            f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev {a.severity} "
            f"{a.kind} | {a.where}: {a.what}"
            + (f" | belongs: {a.belongs}" if a.belongs else "")
            + f" | from {me}. A request for a lead; the fix goes up in the zone's next squash: {m} squash "
            f"{a.zone} --fixes {fid}. Not real: {m} finding-drop {fid} --reason <why>.",
        )


def security_fix_forward(ports: LandingPorts, team: Team, finding: dict, about: str, fix: str) -> None:
    """Raise a security finding under rule 12: it holds no work. One REQUEST to the zone's coordinator to open a
    fix-forward work order that goes up with `fix`, and, when that coordinator is not the orchestrator, one NOTE to
    the orchestrator that it is recorded open. `about` names what the finding is on (work orders or a change); the
    finding's own record is left as it is."""
    coord = ports.zone_coordinator(team, finding["zone"])
    orc = seat_recipient(team.m, "orc")
    fid, zone, by = finding["id"], finding["zone"], finding["by"]
    place = f"{finding['where']}: {finding['what']}"
    m = f"codeteam-land {team.manifest}"
    team.notify(
        coord,
        "REQUEST",
        f"FIX-FORWARD {fid} | zone {zone} | {about} | sev {finding['severity']} security | {place} | from {by}. "
        f"A security finding holds nothing (rule 12): open a fix-forward work order; it goes up with {fix}. "
        f"Not real: {m} finding-drop {fid} --reason <why>.",
    )
    if coord != orc:
        team.notify(
            orc,
            "NOTE",
            f"SECURITY {fid} | zone {zone} | {about} | sev {finding['severity']} | {place} | from {by}. "
            f"Recorded open and sent to {coord} as a fix-forward; it holds no work.",
        )


def spec_doc(where: str) -> bool:
    """Whether the path of where (<path>:<line>, the part before the first ':'), with its '.' and '..' parts
    resolved, is a .md under docs/design/ or rules/: a finding there stays its own fix-forward for the file's owner,
    never joins a batched order."""
    path = posixpath.normpath(where.split(":", 1)[0])
    return path.startswith(("docs/design/", "rules/")) and path.endswith(".md")
