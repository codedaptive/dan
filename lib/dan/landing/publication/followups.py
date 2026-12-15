from __future__ import annotations

import re
from pathlib import Path

import dan.landing.moves.publish as moves_publish
from dan.landing.documents.squash import squash_source
from dan.landing.land_files import (
    FIXES_FILE,
)
from dan.landing.review.closure import close_fixes
from dan.landing.review.findings import FindingsLock
from dan.landing.review.fixes import commit_only_changes, read_fixes
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def queue_zone_moves(ports: LandingPorts, team: Team, zone: str, change: str, step: str) -> None:
    queued = getattr(team, "zone_moves_after_lock", None)
    if queued is None:
        moves_publish.move_published_zones(ports, team, zone, change, step)
    else:
        queued.append((zone, change, step))


def close_published_fixes(
    ports: LandingPorts, team: Team, change_id: str, target: str, squash: str
) -> None:
    """Close each member's fixes using its own squash. The batch shares only the target.
    Retry every other published change in FIXES_FILE order. Each ID closed is printed; a close that fails is one
    stderr line, whatever the exception, and the next goes on, so the publish, which has happened, never stops here.
    Entries of unpublished changes are left."""
    _close_one(ports, team, change_id, target, squash)
    for row in _leftovers(ports, team, change_id):
        _close_one(ports, team, row["change_id"], target, published_squash(ports, team.repo, row))


def _close_one(ports: LandingPorts, team: Team, change_id: str, target: str, squash: str | None) -> None:
    """close_fixes for change_id, printing each ID closed; any exception is one stderr line."""
    try:
        closed = close_fixes(ports, team, change_id, target, squash)
    except Exception as e:
        ports.emit(f"findings fixed by {change_id} not closed: {e}", file=ports.stderr())
        return
    for fid in closed:
        ports.emit(f"closed {fid} (fixed by {change_id})")


def _leftovers(ports: LandingPorts, team: Team, change_id: str) -> list[dict]:
    """The latest published row for each other change with fixes, in fixes file order. The map is read
    under FindingsLock, released before any close; no map: [] and no lock, since FindingsLock's constructor makes the
    findings folder. A map or published log that cannot be read is one stderr line and []: any exception while
    reading or filtering them, such as a file that fails to open, text that is not JSON, a map that is not a JSON
    object, or a published row that is not one."""
    path = team.dir / FIXES_FILE
    if not is_file(path, ports=ports):
        return []
    try:
        with FindingsLock(team, ports=ports):
            fixes = read_fixes(ports.files, path)
        published = {row.get("change_id"): row for row in published_rows(ports, team)}
        aliases = commit_only_changes(ports, team, fixes)
        changes = dict.fromkeys(aliases.get(key, key) for key in fixes)
        return [published[cid] for cid in changes if cid != change_id and cid in published]
    except Exception as e:
        ports.emit(f"published changes' findings not retried: {e}", file=ports.stderr())
        return []


def commit_header(ports: LandingPorts, folder: Path, rev: str) -> tuple[list[str], list[str]]:
    """rev's parents, and the lines of its message as git gives them (unstripped), read in folder."""
    first, *message = ports.history_git(["log", "-1", "--format=%P%n%B", rev], folder).stdout.splitlines()
    return first.split(), message


def published_squash(ports: LandingPorts, repo: Path, row: dict) -> str | None:
    """The squash of the row: landed, or the first of landed's later parents, whose message has the row's
    Wuji-Change-Id line; None when none has it, the row has no landed, or git cannot read them."""
    mark = f"Wuji-Change-Id: {row.get('change_id')}"
    try:
        parents, message = commit_header(ports, repo, row["landed"])
        if mark in map(str.strip, message):
            return row["landed"]
        return next(
            (
                parent
                for parent in parents[1:]
                if mark in map(str.strip, commit_header(ports, repo, parent)[1])
            ),
            None,
        )
    except Exception:
        return None


# The punctuation that may follow a `Request: <wo>` token in prose, stripped from it.
_TRAILING = ".,;:)"


def squash_wos(ports: LandingPorts, folder: Path, commit: str) -> list[str] | None:
    """The work orders commit's squash names, each once, sorted; [] when none names one. It runs after the publish,
    so it never raises: None with one stderr line when they cannot be read.

    commit is the squash S, read with git in folder: its source Z is its `Wuji-Squash-Of:` trailer, else (a merge)
    its second parent; S has neither: None. Each commit of S^1..Z gives the values of its `Wuji-Request: rwt-<wo>`
    lines without the rwt- prefix, or, with none, the token after each `Request:` in it."""
    try:
        return _ccwuji_wos(ports, folder, commit)
    except Exception as e:
        ports.emit(f"work orders of {commit[:12]} not read: {e}", file=ports.stderr())
        return None


def _ccwuji_wos(ports: LandingPorts, folder: Path, commit: str) -> list[str]:
    """The names of the commits S^1..Z of the squash commit (see squash_wos); ValueError when S has no source."""
    parents, message = commit_header(ports, folder, commit)
    source = squash_source(parents, message)
    log = ports.history_git(["log", "--format=%B%x00", f"{parents[0]}..{source}"], folder).stdout
    return sorted({name for body in log.split("\x00") for name in _names(body) if name})


def _names(body: str) -> list[str]:
    """One commit message's names: its Wuji-Request values without rwt-, else its Request: tokens."""
    trailers = [
        line.removeprefix("Wuji-Request:").strip().removeprefix("rwt-")
        for line in body.splitlines()
        if line.startswith("Wuji-Request:")
    ]
    return trailers or [token.rstrip(_TRAILING) for token in re.findall(r"Request:[ \t]*(\S+)", body)]
