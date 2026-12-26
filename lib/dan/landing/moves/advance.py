from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import dan.landing.approval.verify as approval_verify
import dan.landing.moves.locks as moves_locks
import dan.landing.moves.paused as moves_paused
import dan.landing.moves.publish as moves_publish
import dan.landing.moves.records as moves_records
import dan.landing.moves.report as moves_report
import dan.landing.moves.review as moves_review
import dan.landing.moves.worktree as moves_worktree
from dan.landing.approval.retention import unkept_approval
from dan.landing.land_files import (
    MOVES_FILE,
    PUBLISHED_MARK,
)
from dan.landing.moves.move_decision import move_decision
from dan.landing.moves.owed_published import owed_published
from dan.landing.moves.running import mark_running
from dan.landing.moves.save_call_record import save_call_record
from dan.landing.moves.record_zone_base import record_zone_base
from dan.landing.review.fixes import carry_fixes
from dan.landing.shared.commands import git
from dan.model.history import ZoneMove
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def move_zones_onto(
    ports: LandingPorts,
    team: Team,
    base: str,
    zones: list[str],
    published: str | None = None,
    *,
    ended: set[str] | None = None,
) -> dict[str, str]:
    """§9.2-9.3: move each of these zones that has a folder or a zone/<zone> branch (zone_movers; no folder is made for
    one with none) onto base, act on each result and return zone -> decision. `published` is the bare name of the zone
    just published (None when none is known); the main move_zones call names it as "zone/<published>" (None for None).
    A zone other than `published` owed a publish move (owed_published: marked in the previous record or with a
    published row, and its branch not holding its newest published squash; or a squash of it is on base and not on its
    branch) moves first, alone, named as the published
    zone. It is never in another call's --move. The main call holds every other zone that moves, except a held or
    backed-off one.
    A zone whose squash a running landing holds (held_zones) is in no call and not widened: it is kept as "later",
    with PUBLISHED_MARK when it is `published` or owed a publish move, and printed and told once, until the landing
    lets it go. Every call passes
    move_zones a try_lock (hold_checked): after a zone's ZIT lock it takes the zone's landing-hold lock and reads the
    landing record again, and puts the zone off when a running landing now holds its squash; such a zone is kept and
    printed as a held one is. The hold lock is held until move_zones returns; the folder widen, report_moved_zone and
    the messages come after it returns. Zones the library puts off (busy, kept as "later" unless already
    "conflicted" with the same mark), zones whose move the library
    left conflicted (kept as "conflicted", the zone left in place), zones ccwuji refused (kept as "refused@<key>:
    <error>") and zones whose move failed (kept as "failed: <error>") stay in MOVES_FILE; a conflicted move of a zone
    whose folder ccwuji reports paused (paused_replay: after-publish left its replay onto origin conflicted) goes
    through paused_move: settled (kept as "settled") when only receipt files conflict and ccwuji resolve finishes, else
    a conflicted move of the paused commit and its files. All of these stay for the next queue-run pass that gets past
    its restart and position checks; _kept_value says what each result prints and tells. A zone that moves, not held
    or at base, is backed off (backed_off) when its previous value is a refused move under the key it has now: it is
    in no call and keeps that value, with no print and nothing told, until a new key puts it back in the calls. While
    `published` is backed off there is no main call (ccwuji's refusal names the published zone, and marks every zone
    of a call it refuses): each zone the main call would hold waits with it,
    keeping its previous value, or kept as "later" (PUBLISHED_MARK before it when marked) and printed and told when it
    has none (_wait). An unmoved published zone is kept with PUBLISHED_MARK before the value it would otherwise
    have. A mover not `published`,
    marked or held and already at base (zone_at_base: its branch, folder and squash out, if any, descend from base) is
    in no call; when it was in the record its folder, if it has one, is refreshed first (refresh_moved_zone), and it
    leaves the record, printed and told as moved, once that widen ran. Every moved zone leaves the record once its
    folder, if it has one, is refreshed to its zone's paths at the new base (refresh_moved_zone: widen_zone_folder,
    waiting while a ccwuji lock is busy); one that was in the previous record is told as "moved onto <base>" only
    after that refresh ran (or when it has no folder). A zone whose widen was skipped on its held ZIT lock is kept
    as "later" with nothing printed or told, and one whose widen failed as "failed: zone folder not refreshed",
    printed and told once (PUBLISHED_MARK before either for the call's named zone), neither told as moved, so the next pass finds it at base and refreshes it
    again. A zone with neither a folder nor
    a branch that these zones name keeps a failure, a conflicted or refused move, or the mark (folderless_failures);
    the final save merges this call's values with
    other writers' (save_moves_record). Which zones move, each mover's squash out (folder or not) and its approval
    are read once, before the moves, the approval kept only while it stands for the squash's commit
    (standing_approval); a moved zone with an approval record but none passed prints "zone/<zone>: approval not
    re-recorded: <reason>" (unkept_approval), with "; the move left it pending" when its squash is pending; a moved
    zone whose approval was passed but whose move named no settled squash (None or "conflicted") has its approval
    checked again at its squash commit after the move (recheck_moved_approval). Before the
    first move the record is saved with every zone in a call as "pending", PUBLISHED_MARK before it when `published`
    or marked (_save_pending); each zone is saved as "running" while its own move runs (hold_checked), and after each
    call the record is saved again (save_call_record), so a moved zone leaves it and a failed one reads its failure
    while later calls run. A command that dies mid-moves leaves them for retry_zone_moves; the later saves count
    these values as their own. What the call tells is gathered in one notes dict (outcome -> zone names,
    note_move) and sent to the orchestrator as one NOTE (send_move_note) when the work ends, also when the moves raise;
    a call with nothing to tell sends nothing. Each zone of a call whose move the library returned without a failure is added to
    `ended` (bare names) as the call returns, before any post-move step runs."""
    ended = set() if ended is None else ended
    path = team.dir / MOVES_FILE
    previous = moves_records.moves_record(ports, path)
    folders = {z: team.root / "zwt" / z for z in zones if ports.files.is_dir(team.root / "zwt" / z)}
    movers = moves_publish.zone_movers(ports, team, zones, folders)
    squashes = {
        f"zone/{z}": change_id
        for z, folder in movers.items()
        if (change_id := ports.history.squash_out(team.repo, folder, base, f"zone/{z}"))
    }
    commits = {key: moves_worktree.squash_commit(ports, team, change_id) for key, change_id in squashes.items()}
    approved = {
        key: commit
        for key, squash in commits.items()
        if (
            commit := (approval_verify.standing_approval(ports, team, key.removeprefix("zone/"), squash) or {}).get(
                "commit_id"
            )
        )
    }
    unkept = {
        key: reason
        for key in squashes.keys() - approved.keys()
        if (reason := unkept_approval(ports, team, key.removeprefix("zone/"), squashes[key], commits[key]))
    }
    kept = moves_publish.folderless_failures(zones, set(movers), previous)
    unmoved = owed_published(ports, team, previous, movers, base)
    held = moves_records.held_zones(ports, team) & set(movers)
    decisions = dict.fromkeys(held, "later")
    notes = {}
    try:
        for zone in held:
            kept[zone] = (PUBLISHED_MARK if zone == published or zone in unmoved else "") + "later"
            moves_records.note_move(
                ports,
                notes,
                previous.get(zone),
                kept[zone],
                f"zone/{zone}: not moved: {_NOT_MOVED['held']}",
                f"not moved: {_NOT_MOVED['held'].split(';')[0]}",
                zone,
            )
        at_base = {
            z
            for z in movers
            if z != published
            and z not in {*unmoved, *held}
            and moves_publish.zone_at_base(ports, team, z, base, folders.get(z), f"zone/{z}" in squashes)
        }
        decisions.update(dict.fromkeys(at_base, "at base"))
        for zone in (z for z in at_base if previous.get(z) is not None):
            if zone in folders and (
                value := moves_worktree.refresh_moved_zone(ports, team, notes, zone, folders[zone], previous[zone], "")
            ):
                kept[zone] = value
                decisions[zone] = value.removeprefix(PUBLISHED_MARK)
                continue
            decisions[zone] = "moved"
            ports.emit(f"zone/{zone}: moved")
            notes.setdefault(f"moved onto {base}", []).append(zone)
        backoff = {
            z
            for z in movers
            if z not in held | at_base
            and moves_worktree.backed_off(ports, team, previous.get(z), squashes.get(f"zone/{z}"))
        }
        for zone in backoff:
            kept[zone] = previous[zone]
            decisions[zone] = "refused: " + previous[zone].removeprefix(PUBLISHED_MARK).partition(": ")[2]
        marked = [z for z in unmoved if z in movers and z != published and z not in held | backoff]
        calls = [({f"zone/{z}": movers[z]}, z) for z in marked]
        rest = {f"zone/{z}": folder for z, folder in movers.items() if z not in {*marked, *held, *backoff, *at_base}}
        if published in backoff:
            _wait(ports, notes, kept, rest, previous, unmoved)
            decisions |= {key.removeprefix("zone/"): "later" for key in rest}
        elif rest or not held | backoff:
            calls.append((rest, published))
        ours = _save_pending(ports, path, kept, calls, {published, *unmoved}, previous)
        stopped = set()
        resolved = git(ports, team.repo, "rev-parse", "--verify", base, check=False)
        base_commit = resolved.stdout.strip() if not resolved.returncode else None
        for index, (call_folders, named) in enumerate(calls):
            named_key = f"zone/{named}" if named else None
            moves = ports.history.move_zones(
                team.repo,
                base,
                call_folders,
                approved=approved,
                published=named_key,
                try_lock=hold_checked(ports, team, [*call_folders, named_key], stopped, path, ours),
            )
            ended |= {key.removeprefix("zone/") for key, move in moves.items() if move.status != "failed"}
            for key, move in moves.items():
                zone = key.removeprefix("zone/")
                mark = PUBLISHED_MARK if zone == named else ""
                report = (base, squashes.get(key), approved.get(key))
                move = moves_paused.paused_move(ports, team, key, move, folders.get(zone))
                decisions[zone] = move_decision(move)
                value = _kept_value(ports, team, notes, key, move, previous.get(zone), mark, report, zone in stopped)
                if value:
                    kept[zone] = value
                if move.status == "moved" and key in unkept:
                    ports.emit(
                        f"{key}: approval not re-recorded: {unkept[key]}"
                        + ("; the move left it pending" if move.squash == "pending" else "")
                    )
                if move.status == "moved" and key in approved and move.squash in (None, "conflicted"):
                    moves_review.recheck_moved_approval(ports, team, key, base, squashes[key])
                if move.status != "moved":
                    continue
                if base_commit:
                    record_zone_base(ports, team, zone, base_commit)
                carry_fixes(ports, team, commits.get(key), move.squash_commit)
                if zone in folders and (
                    stale := moves_worktree.refresh_moved_zone(
                        ports, team, notes, zone, folders[zone], previous.get(zone), mark
                    )
                ):
                    kept[zone] = stale
                    decisions[zone] = stale.removeprefix(PUBLISHED_MARK)
                elif previous.get(zone) is not None:
                    notes.setdefault(f"moved onto {base}", []).append(zone)
            waiting = {key.removeprefix("zone/") for later, _ in calls[index + 1 :] for key in later}
            ours = save_call_record(ports, path, kept, ours, previous, waiting)
        moves_records.save_moves_record(ports, path, kept, previous, ours=ours)
    finally:
        moves_records.send_move_note(team, notes)
    return decisions


def _save_pending(ports: LandingPorts, path: Path, kept: dict, calls: list, marked: set, previous: dict) -> dict:
    """Save the record before the moves: kept as it stands, plus every zone in a call as "pending",
    PUBLISHED_MARK before it for a zone in marked; nothing is saved when no zone is in a call. Returns the values this
    save left for those zones, so the final save takes them as this call's own, not another writer's."""
    pending = {
        zone: (PUBLISHED_MARK if zone in marked else "") + "pending"
        for call_folders, _ in calls
        for zone in (key.removeprefix("zone/") for key in call_folders)
    }
    if not pending:
        return {}
    record = kept | pending
    moves_records.save_moves_record(ports, path, record, previous)
    return {zone: record[zone] for zone in pending}


def _wait(ports: LandingPorts, notes: dict, kept: dict, rest: dict, previous: dict, unmoved: set) -> None:
    """Keep each zone of rest, waiting with the backed-off published zone: its previous value, or "later"
    (PUBLISHED_MARK before it when it is in unmoved), printed as not moved and added to notes as "not moved: busy",
    when it has none."""
    for zone in (key.removeprefix("zone/") for key in rest):
        kept[zone] = previous.get(zone, (PUBLISHED_MARK if zone in unmoved else "") + "later")
        moves_records.note_move(
            ports,
            notes,
            previous.get(zone),
            kept[zone],
            f"zone/{zone}: not moved: {_NOT_MOVED['later']}",
            f"not moved: {_NOT_MOVED['later'].split(';')[0]}",
            zone,
        )


def _kept_value(
    ports: LandingPorts,
    team: Team,
    notes: dict,
    key: str,
    move: ZoneMove,
    before: object,
    mark: str,
    report: tuple[str, str | None, str | None],
    held: bool,
) -> str | None:
    """The record value for key's move, mark (PUBLISHED_MARK or "") before it, or None when the zone leaves the
    record. A zone put off (busy: a held ZIT lock, and every zone while the published zone's is held; with `held`, a
    running landing holding its squash; kept as "later"), a paused zone whose receipt-only conflicts paused_move
    settled (kept as "settled"), a failure ("failed: <error>", the library's error) and a move ccwuji refused
    ("refused@<key>: <error>", ccwuji's text, key from refused_key) are printed and added to notes
    (as "not moved: <reason up to its first ';'>", "failed: <error>" or "refused by ccwuji: <error>") only when
    `before` (the previous record's value) is not that value, and touch no approval. Unless `held`, a busy zone
    silently keeps a previous "conflicted" value with the same mark. A conflicted move is kept and
    printed under the same rule, with nothing in notes: it goes to report_moved_zone at every pass, which sends the
    coordinator's REQUEST once per set of conflicted commits (a new set keeps the same value here). A moved zone leaves
    the record, is printed (with its conflicts noted) and goes to report_moved_zone, with nothing in notes here:
    move_zones_onto adds its "moved onto <base>" note after the zone's folder refresh. report_moved_zone gets
    `report`."""
    zone = key.removeprefix("zone/")
    if move.status == "moved":
        ports.emit(
            f"{key}: moved"
            + (", with conflicts" if move.conflicts or move.squash == "conflicted" else "")
            + (f"; the squash is pending: {move.error}" if move.error is not None else "")
        )
        moves_report.report_moved_zone(ports, team, key, move, *report)
        return None
    if move.status == "failed":
        value = f"{mark}failed: {move.error}"
        moves_records.note_move(
            ports, notes, before, value, f"{key}: failed: {move.error}", f"failed: {move.error}", zone
        )
        return value
    if move.status == "refused":
        value = f"{mark}refused@{moves_worktree.refused_key(ports, team, report[1])}: {move.error}"
        moves_records.note_move(
            ports,
            notes,
            before,
            value,
            f"{key}: not moved: {_NOT_MOVED['held' if held else 'refused']}: {move.error}",
            f"refused by ccwuji: {move.error}",
            zone,
        )
        return value
    if move.status == "later" and not held and before == mark + "conflicted":
        return before
    value = mark + move.status
    reason = _NOT_MOVED["held" if held else move.status]
    if move.status != "conflicted":
        moves_records.note_move(
            ports, notes, before, value, f"{key}: not moved: {reason}", f"not moved: {reason.split(';')[0]}", zone
        )
        return value
    if before != value:
        ports.emit(f"{key}: not moved: {reason}")
    moves_report.report_moved_zone(ports, team, key, move, *report)
    return value


_NOT_MOVED = {
    "later": "busy; it moves at a later pass",
    "conflicted": "conflicts to resolve",
    "settled": "receipt-only conflicts settled; it moves at the next pass",
    "refused": "ccwuji refused it; it is tried again after a publish, a landing, or a change of its squash",
    "held": "a running landing holds its squash; it moves once that landing lets it go",
}


def hold_checked(ports: LandingPorts, team: Team, keys: list, stopped: set, record: Path, ours: dict):
    """move_zones's try_lock for the zones keyed in keys ("zone/<z>", None skipped). It takes the zone's ZIT lock
    without waiting, as the library's own does, and yields False when that is held. Else, inside it, it takes the
    zone's landing-hold lock and reads the landing record again (held_zones): a zone whose squash a running landing
    holds goes into stopped and yields False; any other is saved as "running" in the record at `record` (mark_running,
    which updates ours) and yields True. The hold lock is held until move_zones returns.
    The zone is read from the lock file's name, the ZIT lock prefix and the quoted key, as the library names it."""

    @contextmanager
    def try_lock(path: Path) -> Iterator[bool]:
        seam = ports.history
        with seam._try_exclusive(path) as free:
            if not free:
                yield False
                return
            zone = {f"{seam.ZIT_LOCK_PREFIX}{quote(key, safe='')}.lock": key for key in keys if key}[
                path.name
            ].removeprefix("zone/")
            with moves_locks.landing_hold_lock(ports, team, zone):
                held = zone in moves_records.held_zones(ports, team)
                if held:
                    stopped.add(zone)
                else:
                    mark_running(ports, record, zone, ours)
                yield not held

    return try_lock
