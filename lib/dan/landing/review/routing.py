"""route_finding: record a filed finding on a published change and tell the designer (spec v5.5 §9 step 7)."""

from __future__ import annotations

import posixpath
from types import SimpleNamespace

from dan.landing.review.batches import daily_fix_forward, docs_fix_forward
from dan.landing.review.designer_note import designer_note
from dan.landing.review.finding_detail import finding_detail
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def route_finding(ports: LandingPorts, team: Team, finding: dict, me: str) -> None:
    """Route the filed row `finding` (a finding on change finding["change_id"] at finding["commit"]) as `me` through
    route_advisory, to go up with a squash of its zone."""
    route_advisory(
        ports,
        team,
        finding,
        me,
        f"change {finding['change_id']} at {finding['commit'][:12]}",
        f"codeteam-land {team.manifest} squash {finding['zone']} --fixes {finding['id']}",
    )


def route_advisory(ports: LandingPorts, team: Team, finding: dict, me: str, about: str, fix: str) -> None:
    """Tell the designer of the recorded row `finding`, filed by `me`; `about` names what it is on and `fix` the
    command it goes up with once authorized. Nothing is requested or scheduled. A comment finding joins the zone's
    docs-only group (docs_fix_forward) and a severity 3 code finding (kind neither security nor comment) the zone's
    group for the day (daily_fix_forward): the finding that opens a group sends the designer one NOTE and a later one
    none. Every other finding, any on a .md under docs/design/ or rules/ (spec_doc) included, sends the designer its
    own NOTE. A finding of kind security goes to security_fix_forward. The caller must not hold FindingsLock: the
    grouped routes take it (fix_batch)."""
    a = SimpleNamespace(**finding)
    if a.kind == "security":
        security_fix_forward(team, finding, about, fix)
    elif a.kind == "comment" and not spec_doc(a.where):
        docs_fix_forward(ports, team, a, a.id, me, about)
    elif a.severity == 3 and a.kind != "comment" and not spec_doc(a.where):
        daily_fix_forward(ports, team, a, a.id, me, about)
    else:
        designer_note(team, a.id, finding_detail(a, about, me), fix)


def security_fix_forward(team: Team, finding: dict, about: str, fix: str) -> None:
    """Raise a security finding under rule 12, which holds no work: one NOTE to the orchestrator that it is recorded
    open, and one designer NOTE naming `fix`, the command it goes up with once authorized. `about` names what the
    finding is on (work orders or a change); the finding's own record is left as it is."""
    fid = finding["id"]
    detail = (
        f"zone {finding['zone']} | {about} | sev {finding['severity']} security | "
        f"{finding['where']}: {finding['what']} | from {finding['by']}. It holds no work (rule 12)."
    )
    team.notify(team.c("orchestrator", "orc"), "NOTE", f"SECURITY {fid} | {detail} Recorded open.")
    designer_note(team, fid, detail, fix)


def spec_doc(where: str) -> bool:
    """Whether the path of where (<path>:<line>, the part before the first ':'), with its '.' and '..' parts
    resolved, is a .md under docs/design/ or rules/: a finding there is its own advisory for the file's owner,
    never one of a group."""
    path = posixpath.normpath(where.split(":", 1)[0])
    return path.startswith(("docs/design/", "rules/")) and path.endswith(".md")
