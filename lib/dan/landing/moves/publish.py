from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.moves.advance as moves_advance
import dan.landing.moves.records as moves_records
from dan.landing.land_files import (
    MOVES_FILE,
    PUBLISHED_MARK,
)
from dan.landing.moves.locks import moves_run_lock
from dan.landing.moves.marked_zones import marked_zones
from dan.landing.moves.move_zone_name import move_zone_name
from dan.landing.moves.owed_published import owed_published
from dan.landing.moves.raised_record import raised_record
from dan.landing.shared.commands import die, git
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def move_published_zones(ports: LandingPorts, team: Team, zone: str, change: str, step: str) -> None:
    """A publish's zone moves (§9): every v55 zone moves onto base (but one a landing holds, one already at base, or
    one ccwuji refused under an unchanged refused_key; while `zone` is such a refused one, only zones owed a publish
    move proceed), naming move_zone_name(`zone`) as the published one (none for a `docs:<request>` key), and moving
    each other zone owed a publish move alone, as published (move_zones_onto). The publish stands when the moves raise.
    A JjError,
    ValueError or OSError exits 1 with `{step} {change}: moves after the publish failed: ...` (any other exception
    propagates): one snapshot of which zones move (zone_movers: a zwt folder or a zone/<zone> branch) decides both parts
    of MOVES_FILE, the failures, conflicted and refused moves and published marks it held for zones with neither
    (folderless_failures, reading the record through moves_record, so one that is missing or not a JSON object counts as
    empty) and, for every zone that moves, "failed-after-publish" when its move was running or had failed and "pending"
    when it had not started (raised_record; a zone whose move the library already returned without a failure is left out once its call's save dropped
    it, and is "pending" while still "running"), carrying PUBLISHED_MARK for `published`, previously marked zones
    and zones owed a publish move (owed_published)
    for the next queue-run pass, saved through save_moves_record, which
    keeps a value another writer recorded since that read where this call keeps none or the value carries PUBLISHED_MARK
    and this call's does not. move_zones_onto itself first saves every zone it is about to move as "pending" and each
    as "running" while its move runs (PUBLISHED_MARK for the published and marked ones), so a command that dies
    mid-moves, which this failure path does not catch, leaves them for retry_zone_moves. A publish cleans no zone
    folder's build output (SPEC-build-output-clean §2). queue_zone_moves calls it, or moves_after_lock once the
    landing lock is released and before its command returns."""
    with moves_run_lock(ports, team):
        published = move_zone_name(zone)
        ended = set()
        try:
            moves_advance.move_zones_onto(
                ports,
                team,
                team.m.get("base", "main"),
                folders_coordinators.v55_zones(team),
                published=published,
                ended=ended,
            )
        except (JjError, ValueError, OSError) as e:
            zones = folders_coordinators.v55_zones(team)
            folders = {z: team.root / "zwt" / z for z in zones if ports.files.is_dir(team.root / "zwt" / z)}
            movers = set(zone_movers(ports, team, zones, folders))
            path = team.dir / MOVES_FILE
            previous = moves_records.moves_record(ports, path)
            marked = marked_zones(
                previous, published, owed_published(ports, team, previous, movers, team.m.get("base", "main"))
            )
            kept = folderless_failures(zones, movers, previous) | raised_record(movers, marked, previous, ended)
            moves_records.save_moves_record(ports, path, kept, previous)
            die(
                ports,
                f"{step} {change}: moves after the publish failed: {e}; every zone with a folder or a branch is "
                "retried at the next queue-run pass that gets past its checks, and a failed zone with neither stays "
                "listed until one returns",
                1,
            )


@contextmanager
def moves_after_lock(ports: LandingPorts, team: Team) -> Iterator[None]:
    """Wrapped around a `with Lock(team)` block, so a publish under the landing lock does not move zones there (SPEC
    v5.5 §8 G8 names only the review's re-read as under it): while the block runs, team.zone_moves_after_lock is a list
    on which queue_zone_moves queues one (zone, change, step) per batch or lone publish. When the
    block ends, normally or by an exception (KeyboardInterrupt aside), the lock is released and every queued publish's
    moves run in publish order (move_published_zones), each even when one before it raised. They run in this process,
    before the `with` statement returns or raises: the lock is free meanwhile, so another process can land, but this
    process's next landing (its command's return, queue-run's next advance_queue pass) starts only after them. The
    block's own exception or non-zero exit then wins; else the first failed move's exception (its SystemExit or other
    Exception) is raised."""
    queued = team.zone_moves_after_lock = []
    try:
        yield
    except (Exception, SystemExit) as e:
        failed = _move_each(ports, team, queued)
        if not isinstance(e, SystemExit) or e.code or failed is None:
            raise
        raise failed from None
    finally:
        del team.zone_moves_after_lock
    failed = _move_each(ports, team, queued)
    if failed is not None:
        raise failed


def _move_each(ports: LandingPorts, team: Team, queued: list[tuple[str, str, str]]) -> SystemExit | Exception | None:
    """Run each queued publish's moves in order; the first SystemExit or Exception they raised, or None."""
    first = None
    for zone, change, step in queued:
        try:
            move_published_zones(ports, team, zone, change, step)
        except (Exception, SystemExit) as e:
            first = e if first is None else first
    return first


def folderless_failures(zones: list[str], movers: set[str], previous: dict) -> dict:
    """The previous MOVES_FILE values of the zones in `zones` that are not in `movers` (the bare names of the zones that
    had a zwt/<zone> folder or a zone/<zone> branch in the caller's one snapshot, zone_movers; the disk is not read
    here) whose value is a failure, a string starting "failed" ("failed: <error>" or "failed-after-publish"), a move
    left "pending" or "running" by a command that died, a move with conflicts to resolve (starting "conflicted"), a
    move ccwuji refused (starting "refused"), or marks a published zone not yet moved (starting PUBLISHED_MARK), kept
    as they are. Each was reported when it was first recorded: by
    move_zones_onto (its print, with a line in the run's one NOTE for a put-off, failed or refused move or a REQUEST for a conflict) or by
    move_published_zones's exit message; so nothing is printed or sent here. Such a zone leaves the record when a pass
    finds its folder or branch and it moves, or when a pass's zones omit it."""
    return {
        z: previous[z]
        for z in zones
        if z not in movers
        and isinstance(previous.get(z), str)
        and previous[z].startswith(("failed", "pending", "running", "conflicted", "refused", PUBLISHED_MARK))
    }


def zone_movers(ports: LandingPorts, team: Team, zones: list[str], folders: dict[str, Path]) -> dict[str, Path]:
    """The zones of `zones` a publish's moves take, each mapped to its zwt folder: `folders` (the caller's one snapshot
    of the zones with that folder), plus each other zone with a zone/<zone> branch (zone_branch_exists). A folderless
    zone's path does not exist: its branch moves and no folder is made."""
    return folders | {
        z: team.root / "zwt" / z for z in zones if z not in folders and zone_branch_exists(ports, team, z)
    }


def zone_branch_exists(ports: LandingPorts, team: Team, zone: str) -> bool:
    """Whether team.repo has the git branch zone/<zone>. git runs in team.repo, so a team.repo that is missing (git
    cannot start there) or has no git repo at or above it answers no branch; one inside another git repo is asked in
    that repo."""
    try:
        return not git(
            ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}", check=False
        ).returncode
    except OSError:
        return False


def zone_at_base(ports: LandingPorts, team: Team, zone: str, base: str, folder: Path | None, squashed: bool) -> bool:
    """Whether the zone is already on base: base is an ancestor of team.repo's zone/<zone> branch, of the folder's HEAD
    when folder is not None, and of its squash out (refs/wuji/squash/<zone> in team.repo) when squashed (git
    merge-base --is-ancestor exits 0 for each). Such a zone has nothing to move, so move_zones_onto leaves it out of
    every call when it is not published, marked or held. Any nonzero exit answers False (git exits 128 in a folder that
    is not a repository); so does an OSError, which a missing repo or folder gives, since git never starts there, and
    git that cannot run. A False zone goes to the move."""
    reads = (
        [(team.repo, f"refs/heads/zone/{zone}")]
        + ([(folder, "HEAD")] if folder is not None else [])
        + ([(team.repo, f"refs/wuji/squash/{zone}")] if squashed else [])
    )
    try:
        return not any(
            git(ports, cwd, "merge-base", "--is-ancestor", base, rev, check=False).returncode for cwd, rev in reads
        )
    except OSError:
        return False
