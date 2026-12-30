"""fix_batch: one fix-forward record holds a zone's batched findings (spec v5.5 §9 step 7)."""

from __future__ import annotations

import json
from pathlib import Path

from dan.landing.review.designer_note import designer_note
from dan.landing.review.finding_detail import finding_detail
from dan.landing.review.findings import FindingsLock, load_findings
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def fix_batch(ports: LandingPorts, team: Team, name: str, head: dict, fid: str) -> tuple[bool, Path]:
    """Add finding fid to the record team.dir/fix-forward/<name>.json ({**head, "fixes": [ids]}) and return whether
    fid starts the order, with the record's path. fid starts it when there is no record or none of the ids in it is
    still open in its findings file: the record is then reset to fixes [fid]; otherwise fid is appended. The read,
    the check and the write run under FindingsLock, so two filers cannot both start the order; the caller must not
    hold that lock."""
    path = team.dir / "fix-forward" / f"{name}.json"
    with FindingsLock(team, ports=ports):
        fixes = json.loads(ports.files.read_text(path)).get("fixes") if ports.files.exists(path) else []
        starts = not isinstance(fixes, list) or not any(_is_open(ports, team, i) for i in fixes)
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, json.dumps({**head, "fixes": [fid] if starts else fixes + [fid]}, indent=2) + "\n")
    return starts, path


def _is_open(ports: LandingPorts, team: Team, fid: str) -> bool:
    """Whether finding fid (<feature>#<n>) is in state open in its feature's findings file."""
    return any(x["id"] == fid and x["state"] == "open" for x in load_findings(team, fid.rsplit("#", 1)[0], ports=ports))


def daily_fix_forward(ports: LandingPorts, team: Team, a, fid: str, me: str, about: str) -> None:
    """Add finding fid to zone a.zone's group for today (fix_batch, record fix-forward/<zone>-<day>.json). The finding
    that opens it sends the designer one NOTE naming the record; a later one writes one stderr line naming it. `about`
    is what the finding is on (a change, or work orders)."""
    day = now(ports)[:10]
    starts, record = fix_batch(ports, team, f"{a.zone}-{day}", {"zone": a.zone, "day": day}, fid)
    if not starts:
        ports.error(f"{fid}: joins the severity 3 group in {record}")
        return
    _note_opened(team, a, fid, me, about, f"the zone's severity 3 group for {day}", record)


def docs_fix_forward(ports: LandingPorts, team: Team, a, fid: str, me: str, about: str) -> None:
    """Add finding fid to zone a.zone's docs-only group (fix_batch, record fix-forward/docs-<zone>.json). The finding
    that opens it sends the designer one NOTE naming the record; a later one writes one stderr line naming it. `about`
    is what the finding is on (a change, or work orders)."""
    starts, record = fix_batch(ports, team, f"docs-{a.zone}", {"zone": a.zone}, fid)
    if not starts:
        ports.error(f"{fid}: joins the docs-only group in {record}")
        return
    _note_opened(team, a, fid, me, about, "the zone's docs-only group", record)


def _note_opened(team: Team, a, fid: str, me: str, about: str, group: str, record: Path) -> None:
    """The designer NOTE for `group`, newly opened by finding fid and kept in `record`."""
    designer_note(team, fid, f"{finding_detail(a, about, me)} This opens {group}, recorded in {record}.")
