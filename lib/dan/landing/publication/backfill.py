from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import dan.landing.publication.followups as publication_followups
from dan.landing.findings.counts import aware_time
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.landing.workspace import Lock
from dan.landing.shared.commands import die
from dan.paths.landing import PUBLISHED_FILE
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_backfill_wos(ports: LandingPorts, team: Team, a: object) -> None:
    """Give each PUBLISHED_FILE row whose time is at or after a.since (ISO 8601, naive is local time) and that has no
    wos key the work orders of its squash (squash_wos), and print `<line number> <zone> <change_id> <wos as JSON>` for
    each row filled. The squash S (the approved squash, the commit a publish passes squash_wos) is the row's
    landed commit when its message has `Wuji-Change-Id: <change_id>`, else
    the first of landed's later parents (not the first) whose message has it. A row whose S is not found or whose wos
    cannot be read stays as it is, with a stderr line naming its line number (and squash_wos's own line when it cannot
    read the commits).

    With a.dry_run the record is not written: the lines, then
    `dry run: the record is not written`. Otherwise, under the landing lock and refused while a landing waits
    (LANDING_FILE), when any row is filled the record is replaced at once by a temp file in team.dir in which
    each filled row is that row with "wos" right after "landed" and every other line is byte-identical; then the lines
    and `filled <n> rows of <file>`. Refused for a --since that does not parse."""
    since = aware_time(a.since)
    if since is None:
        die(ports, f"backfill-wos: --since {a.since!r} is not an ISO 8601 time")
    path = team.dir / PUBLISHED_FILE
    if a.dry_run:
        _print(ports, _filled(ports, team, path, since)[1])
        ports.emit("dry run: the record is not written")
        return
    with Lock(ports, team):
        if ports.files.exists(team.dir / LANDING_FILE):
            die(ports, f"backfill-wos: a landing waits for its verdict ({LANDING_FILE}); run it again once it ends")
        lines, filled = _filled(ports, team, path, since)
        if filled:
            temp = team.dir / f".{PUBLISHED_FILE}.backfill"
            ports.files.write_text(temp, "".join(lines))
            ports.files.move_atomic(temp, path)
    _print(ports, filled)
    ports.emit(f"filled {len(filled)} rows of {PUBLISHED_FILE}")


def _filled(
    ports: LandingPorts, team: Team, path: Path, since: dt.datetime
) -> tuple[list[str], list[tuple[int, dict]]]:
    """The record's lines with the rows due filled in, and (line number, filled row) for each row filled."""
    lines = ports.files.read_text(path).splitlines(keepends=True) if is_file(path, ports=ports) else []
    filled = []
    for number, line in enumerate(lines, 1):
        row = json.loads(line) if line.strip() else {}
        if "wos" in row or (t := aware_time(row.get("time"))) is None or t < since:
            continue
        squash = _squash(ports, team.repo, row)
        wos = None if squash is None else publication_followups.squash_wos(ports, team.repo, squash)
        if wos is None:
            ports.emit(
                f"backfill-wos: line {number} ({row.get('change_id')}): its squash's work orders were not found",
                file=ports.stderr(),
            )
            continue
        row = _with_wos(row, wos)
        lines[number - 1] = json.dumps(row) + "\n"
        filled.append((number, row))
    return lines, filled


def _squash(ports: LandingPorts, repo: Path, row: dict) -> str | None:
    """The squash of the row: landed, or the first of landed's later parents, whose message has the row's
    Wuji-Change-Id line; None when none has it, the row has no landed, or git cannot read them."""
    mark = f"Wuji-Change-Id: {row.get('change_id')}"
    try:
        parents, message = publication_followups.commit_header(ports, repo, row["landed"])
        if mark in map(str.strip, message):
            return row["landed"]
        return next(
            (
                parent
                for parent in parents[1:]
                if mark in map(str.strip, publication_followups.commit_header(ports, repo, parent)[1])
            ),
            None,
        )
    except Exception:
        return None


def _with_wos(row: dict, wos: list[str]) -> dict:
    """row with "wos" right after "landed", so the rest keep their order."""
    out = {}
    for key, value in row.items():
        out[key] = value
        if key == "landed":
            out["wos"] = wos
    return out


def _print(ports: LandingPorts, filled: list[tuple[int, dict]]) -> None:
    for number, row in filled:
        ports.emit(f"{number} {row['zone']} {row['change_id']} {json.dumps(row['wos'])}")
