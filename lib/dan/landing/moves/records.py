from __future__ import annotations

import json
from pathlib import Path

import dan.landing.landing.membership as landing_membership
import dan.landing.moves.locks as moves_locks
import dan.landing.moves.publish as moves_publish
from dan.buildq.read_json import read_json
from dan.landing.land_files import (
    LANDING_FILE,
    MOVES_FILE,
    PUBLISHED_MARK,
)
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import git
from dan.landing.shared.records import save_record
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def held_zones(ports: LandingPorts, team: Team) -> set[str]:
    """The zones whose squash the waiting landing record (LANDING_FILE) names, each member's "zone"; none when there
    is no record. Read once before the moves, and again under each zone's landing-hold lock just before its rebase
    (hold_checked). The landing code removes or rewrites that record when it lets the squashes go."""
    rec = read_json(ports.files, team.dir / LANDING_FILE)
    return (
        {member.get("zone") for member in landing_membership.landing_members(rec)} - {None}
        if isinstance(rec, dict)
        else set()
    )


def save_moves_record(ports: LandingPorts, path: Path, kept: dict, previous: dict, ours: dict | None = None) -> None:
    """Save kept as the MOVES_FILE record at path, merged with what another writer (a queue-run retry beside an
    after-publish call; the moves run outside the landing lock) recorded since `previous` was read. A zone whose
    current value differs from `previous` and from `ours` (what the caller itself saved since that read) keeps the
    current value when kept has none for it, or when the current value carries PUBLISHED_MARK and kept's does not, so
    a publish's mark survives a retry moving the same zone; otherwise kept decides. A zone of kept that is in
    `previous` or `ours` but gone from the current record, and that this call did not move (its value, PUBLISHED_MARK
    stripped, is "later", or it equals the zone's `previous` or `ours` value), is dropped: another writer moved it
    since. An empty result removes the record. An exclusive flock on MOVES_FILE + ".lock" beside the record covers
    only the re-read and the save, so no other save_moves_record call saves between them; the moves are not under
    it. Every MOVES_FILE writer goes through it: move_zones_onto (twice per call: before the moves and after them),
    move_published_zones's failure path, and mark_published_moves."""
    ours = ours or {}
    with moves_locks.file_lock(ports, path.with_name(path.name + ".lock")):
        current = moves_record(ports, path)
        for zone, value in current.items():
            mine = kept.get(zone)
            if (
                value != previous.get(zone)
                and value != ours.get(zone)
                and (mine is None or value.startswith(PUBLISHED_MARK) and not mine.startswith(PUBLISHED_MARK))
            ):
                kept[zone] = value
        for zone in [
            z for z, value in kept.items() if z not in current and _carried(value, previous.get(z), ours.get(z))
        ]:
            del kept[zone]
        if kept:
            save_record(ports, path, kept)
        else:
            ports.files.remove(path, missing_ok=True)


def _carried(value: str, before: str | None, own: str | None) -> bool:
    """Whether value is one this call did not move: the zone was in the record it read (before) or saved (own), and
    value, PUBLISHED_MARK stripped, is "later" or equals one of those."""
    return (before is not None or own is not None) and (
        value.removeprefix(PUBLISHED_MARK) == "later" or value in (before, own)
    )


def moves_record(ports: LandingPorts, path: Path) -> dict:
    """MOVES_FILE's JSON object, the one reader of that record. A missing or unreadable file, text that is not JSON,
    and JSON that is not an object all read as {}, with no exception for those cases, so a damaged record is replaced
    or removed by a later pass instead of stopping it. A missing file is not read at all."""
    if not is_file(path, ports=ports):
        return {}
    try:
        record = json.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def unmoved_published(record: dict) -> list[str]:
    """The zones a MOVES_FILE record marks as published and not moved (a value starting PUBLISHED_MARK), in record
    order."""
    return [zone for zone, value in record.items() if isinstance(value, str) and value.startswith(PUBLISHED_MARK)]


def zone_holds_published(ports: LandingPorts, team: Team, zone: str) -> bool:
    """Whether team.repo's zone/<zone> branch already holds the zone's newest published squash: the last of
    published_rows with this zone, landed at its `landed` commit (its `commit` when it has none), is an ancestor of
    refs/heads/zone/<zone> (git merge-base --is-ancestor exits 0). A zone with no such row, a row with neither commit,
    a nonzero exit or an OSError (a missing repo, or git that cannot run) answers False. move_zones_onto and
    move_published_zones drop such a zone's stale published mark, so it moves as a plain move."""
    rows = [row for row in published_rows(ports, team) if row.get("zone") == zone]
    landed = rows[-1].get("landed", rows[-1].get("commit")) if rows else None
    if not landed:
        return False
    try:
        return (
            git(
                ports, team.repo, "merge-base", "--is-ancestor", landed, f"refs/heads/zone/{zone}", check=False
            ).returncode
            == 0
        )
    except OSError:
        return False


def mark_published_moves(ports: LandingPorts, team: Team, zones: list[str]) -> None:
    """Mark each of these zones that moves (zone_movers: a zwt folder or a zone/<zone> branch) in MOVES_FILE as
    published and owed a move (PUBLISHED_MARK + "failed-after-publish"), keeping a value that already carries the mark;
    a zone that does not move is not marked, and with none to mark it writes nothing. Only the marks are saved, against
    an empty `previous`, so every other zone keeps the value save_moves_record re-reads from the record under its lock.
    A batch publish calls it once for all its member zones before its single move pass, so move_zones_onto moves each
    marked zone other than the one it is called for alone, named as the published zone, whether or not it has a folder;
    a command that dies first leaves the marks for retry_zone_moves."""
    folders = {z: team.root / "zwt" / z for z in zones if ports.files.is_dir(team.root / "zwt" / z)}
    zones = list(moves_publish.zone_movers(ports, team, zones, folders))
    if not zones:
        return
    path = team.dir / MOVES_FILE
    previous = moves_record(ports, path)
    marks = {
        zone: previous[zone] if zone in unmoved_published(previous) else PUBLISHED_MARK + "failed-after-publish"
        for zone in zones
    }
    save_moves_record(ports, path, marks, {})


def note_move(
    ports: LandingPorts, notes: dict[str, list[str]], before: object, value: str, line: str, outcome: str, zone: str
) -> None:
    """Record a zone move's result once per change of its moves-record value: when `before` (the previous record's
    value) is not `value`, print line and add zone to notes under outcome; otherwise do nothing. Sends nothing:
    send_move_note sends a run's notes."""
    if before != value:
        ports.emit(line)
        notes.setdefault(outcome, []).append(zone)


def send_move_note(team: Team, notes: dict[str, list[str]]) -> None:
    """Send one run of moves' notes (outcome -> zone names, from note_move) to the orchestrator as one NOTE, each
    outcome with its count and names, in the order they were found; send nothing when notes is empty."""
    if notes:
        team.notify(
            seat_recipient(team.m, "orc"),
            "NOTE",
            "zone moves: "
            + "; ".join(f"{outcome} ({len(names)}): {', '.join(names)}" for outcome, names in notes.items()),
        )
