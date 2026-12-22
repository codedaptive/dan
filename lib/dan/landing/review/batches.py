"""fix_batch: one fix-forward record holds a zone's batched findings (spec v5.5 §9 step 7)."""

from __future__ import annotations

import json
from pathlib import Path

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


def daily_fix_forward(ports: LandingPorts, team: Team, a, fid: str, me: str, about: str, fix: str) -> None:
    """Add finding fid to zone a.zone's fix-forward for today (fix_batch, record fix-forward/<zone>-<day>.json). The
    finding that starts it sends one REQUEST to the zone's coordinator naming the record; `about` is what the finding
    is on (a change, or work orders) and `fix` the sentence saying how the order goes up. A finding that joins it
    sends no message and writes one stderr line naming the record."""
    day = now(ports)[:10]
    starts, record = fix_batch(ports, team, f"{a.zone}-{day}", {"zone": a.zone, "day": day}, fid)
    if not starts:
        ports.error(f"{fid}: joins the fix-forward in {record}")
        return
    m = f"codeteam-land {team.manifest}"
    team.notify(
        ports.zone_coordinator(team, a.zone),
        "REQUEST",
        f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev 3 {a.kind} | {a.where}: {a.what}"
        + (f" | belongs: {a.belongs}" if a.belongs else "")
        + f" | from {me}. This is the zone's severity 3 fix-forward for {day}: every later severity 3 code "
        f"finding in {a.zone} that day joins it in {record}. {fix}. "
        f"Not real: {m} finding-drop {fid} --reason <why>.",
    )


def docs_fix_forward(ports: LandingPorts, team: Team, a, fid: str, me: str, about: str, route: str) -> None:
    """Add finding fid to zone a.zone's docs-only work order (fix_batch, record fix-forward/docs-<zone>.json). The
    finding that starts it tells the guard how that order is cut, fixed and carried up: one REQUEST when someone else
    filed it, or, when the guard filed it himself (me is the guard), no message and the same text on stderr, so his
    start never rests on a message to himself. `about` is what the finding is on (a change, or work orders) and
    `route` the clause after the guard's name saying what he does with the order and the commands it goes up with.
    A finding that joins it sends no message and writes one stderr line naming the record."""
    starts, record = fix_batch(ports, team, f"docs-{a.zone}", {"zone": a.zone}, fid)
    if not starts:
        ports.error(f"{fid}: joins the docs-only work order in {record}")
        return
    m = f"codeteam-land {team.manifest}"
    guard = team.c("kong", team.m.get("guard", "Kong"))
    text = (
        f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev {a.severity} comment | {a.where}: {a.what}"
        + (f" | belongs: {a.belongs}" if a.belongs else "")
        + f" | from {me}. This starts the zone's docs-only work order: every later comment finding in "
        f"{a.zone} joins it in {record} while any of its ids is open. {guard} {route}. "
        f"Not real: {m} finding-drop {fid} --reason <why>."
    )
    if me == guard:
        ports.error(text)
        return
    team.notify(guard, "REQUEST", text)
