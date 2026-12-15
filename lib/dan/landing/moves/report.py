from __future__ import annotations

from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.moves.review as moves_review
from dan.buildq.read_json import read_json
from dan.paths.landing import receipt_path
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

# {zone: sorted commit IDs} of the conflicted set each zone's coordinator was last told about in a not-moved REQUEST.
_SENT_FILE = "v55-fold-sent.json"


def report_moved_zone(
    ports: LandingPorts, team: Team, key: str, move: ZoneMove, base: str, change_id: str | None, approved: str | None
) -> None:
    """A zone's conflicts go to its coordinator as a REQUEST, each commit with its files ("<commit>: <file>, <file>",
    commits joined by "; "): the move's, or for a conflicted move that names none and no squash commit, the paused
    replay `ccwuji status` reports in the zone folder (shared's move gives a zone already paused so). A conflicted
    move (status "conflicted", the zone left in place) names the conflicts to resolve before it moves onto base at
    the next pass, and, when the zone folder holds a paused replay (read for every conflicted move with no squash
    commit, whether it paused in this pass or before), "its replay of <commit> onto <onto> is paused in <zone
    folder>", so its coordinator can resume it there. When every conflicted file is a receipt (ones the replay left
    paused), it says these are receipts, not work, each taking base's version, or removed where base has none,
    through `ccwuji resolve --actor <name>` in the zone folder (SPEC v5.5 §11, "A conflict only on receipt files":
    where ccwuji pauses the step, the script settles through `ccwuji resolve`). It is sent once per set of
    conflicted commits, not at every pass (SPEC v5.5 §9 step 3, the message), against the set last sent for the zone
    in team.dir's v55-fold-sent.json, which a move clears. A zone that moved with conflicts (in its commits, or its
    squash out conflicted) names them at every pass. Either names the squash commit when no conflict is listed, and
    says "none listed" when there is no squash commit either, or the paused replay names no file (ccwuji may refuse
    with an empty map). The
    squash out (change_id, read before the move, names it in the lines), "unchanged" or "changed" by ccwuji's answer,
    goes to keep_moved_approval, which keeps its approval (at approved, read before the move) only when its own patch
    is the approved one's (SPEC v5.5 §7 step 4), whatever ccwuji answered. A pending squash (not approved yet) needs nothing here; move_zones_onto prints why a
    record it did not pass was not kept (unkept_approval)."""
    folder, paused = (
        _paused_replay(ports, team, key) if move.status == "conflicted" and not move.squash_commit else (None, None)
    )
    conflicts = move.conflicts or ({paused["commit"]: tuple(paused["files"])} if paused and paused["files"] else {})
    waits = f"; its replay of {paused['commit']} onto {paused['onto']} is paused in {folder}" if paused else ""
    where = "; ".join(f"{commit}: {', '.join(paths)}" for commit, paths in conflicts.items()) or move.squash_commit
    where = f" in {where}" if where else ", none listed"
    coordinator = folders_coordinators.zone_coordinator(team, key.removeprefix("zone/"))
    if move.status == "conflicted":
        if _record_sent(ports, team, key, sorted(conflicts)):
            what = (
                f"conflicts in receipt files only{where}; these are receipts, not work: each takes {base}'s "
                f"version, or is removed where {base} has none, through ccwuji resolve --actor <name> in the "
                "zone folder"
                if not jin2(team.m) and _receipts_only(conflicts)
                else f"conflicts to resolve{where}"
            )
            team.notify(
                coordinator,
                "REQUEST",
                f"{key} not moved: {what}{waits}; it moves onto {base} at the next pass once none is left",
            )
    else:
        _record_sent(ports, team, key, None)
        if move.squash == "conflicted" or move.conflicts:
            team.notify(coordinator, "REQUEST", f"{key} moved onto {base}, with conflicts{where}")
    if move.squash in ("unchanged", "changed") and approved is not None:
        moves_review.keep_moved_approval(ports, team, key, move, base, change_id, approved)


def _paused_replay(ports: LandingPorts, team: Team, key: str) -> tuple[Path, dict | None]:
    # (zone folder, its paused replay {commit, onto, files} or None). Wuji 0.9.4 writes a conflicted replay's pause
    # into the zone folder when that folder is at the zone's tip. A zone paused in this pass reaches the move with its
    # files; a zone already paused reaches it with none, so `ccwuji status` in the folder gives them. Either way the
    # folder and onto come only from status. A pause that names no commit or no onto is not used here; files default
    # to none.
    folder = team.root / "zwt" / key.removeprefix("zone/")
    if not ports.files.is_dir(folder):
        return folder, None
    try:
        paused = ports.history.codeteam_ccwuji(["status"], folder, actor=None).get("paused") or {}
    except JjError:
        return folder, None
    if not paused.get("commit") or not paused.get("onto"):
        return folder, None
    return folder, {**paused, "files": list(paused.get("files") or [])}


def _receipts_only(conflicts: dict[str, tuple[str, ...]]) -> bool:
    # SPEC v5.5 §11 "A conflict only on receipt files": every conflicted file (at least one) is a receipt, under
    # validation/jin/ or .jin/ at the repo root (receipt_path), the same rule as drain_items._receipts_only.
    paths = [path for paths in conflicts.values() for path in paths]
    return bool(paths) and all(receipt_path(p) for p in paths)


def _record_sent(ports: LandingPorts, team: Team, key: str, commits: list[str] | None) -> bool:
    # Sets key's zone's entry to commits (None removes it) and says whether that changed it; the file is written only
    # on a change, so a repeat pass leaves it alone.
    path, zone = team.dir / _SENT_FILE, key.removeprefix("zone/")
    sent = read_json(ports.files, path) or {}
    if sent.get(zone) == commits:
        return False
    if commits is None:
        del sent[zone]
    else:
        sent[zone] = commits
    save_record(ports, path, sent)
    return True
