from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_zones_onto(team: Team, base: str, zones: list[str], published: str | None = None) -> None:
    """§9.2-9.3: move each of these zones that has a folder or a zone/<zone> branch (zone_movers; no folder is made for
    one with none) onto base and act on each result. `published` is the bare name of the zone just published (None when
    none is known); the main move_zones call names it as "zone/<published>" (None for None). A zone other than
    `published` that the previous record marks as published and not moved (unmoved_published: a failed publish's moves,
    or mark_published_moves for a batch's member zones) is moved first, alone, in a call that names it as the published
    zone, unless its branch already holds its newest published squash (zone_holds_published: the mark is stale and it
    moves as any other zone); the main call holds every other zone that moves, except a held or backed-off one (next). A zone whose squash a
    running landing holds (held_zones) is in no call and not widened: it is kept as "later", with PUBLISHED_MARK when it
    is `published` or marked, and printed and told once, until the landing lets it go. Every call passes
    move_zones a try_lock (hold_checked): after a zone's ZIT lock it takes the zone's landing-hold lock and reads the
    landing record again, and puts the zone off when a running landing now holds its squash; such a zone is kept and
    printed as a held one is. The hold lock is held until move_zones returns; the folder widen, report_moved_zone and
    the messages come after it returns. Zones the library puts off (busy, kept as "later"), zones whose move the library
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
    first move the record is saved with every zone in a call as "failed-after-publish", PUBLISHED_MARK before it when
    `published` or marked (_save_pending), so a command that dies mid-moves leaves them for retry_zone_moves; the final
    save counts those values as its own. What the call tells is gathered in one notes dict (outcome -> zone names,
    note_move) and sent to the orchestrator as one NOTE (send_move_note) when the work ends, also when the moves raise;
    a call with nothing to tell sends nothing."""
    path = team.dir / host.MOVES_FILE
    previous = host.moves_record(path)
    folders = {z: team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    movers = host.zone_movers(team, zones, folders)
    squashes = {f"zone/{z}": change_id for z, folder in movers.items()
                if (change_id := host.codeteam_jj.squash_out(team.repo, folder, base, f"zone/{z}"))}
    commits = {key: host.squash_commit(team, change_id) for key, change_id in squashes.items()}
    approved = {key: commit for key, squash in commits.items()
                if (commit := (host.standing_approval(team, key.removeprefix("zone/"), squash) or {}).get("commit_id"))}
    unkept = {key: reason for key in squashes.keys() - approved.keys() if (reason := host.unkept_approval(
        team, key.removeprefix("zone/"), squashes[key], commits[key]))}
    kept = host.folderless_failures(zones, set(movers), previous)
    unmoved = [z for z in host.unmoved_published(previous) if not host.zone_holds_published(team, z)]
    held = host.held_zones(team) & set(movers)
    notes = {}
    try:
        for zone in held:
            kept[zone] = (host.PUBLISHED_MARK if zone == published or zone in unmoved else "") + "later"
            host.note_move(notes, previous.get(zone), kept[zone], f"zone/{zone}: not moved: {_NOT_MOVED['held']}",
                           f"not moved: {_NOT_MOVED['held'].split(';')[0]}", zone)
        at_base = {z for z in movers if z != published and z not in {*unmoved, *held}
                   and host.zone_at_base(team, z, base, folders.get(z), f"zone/{z}" in squashes)}
        for zone in (z for z in at_base if previous.get(z) is not None):
            if zone in folders and (value := host.refresh_moved_zone(team, notes, zone, folders[zone], previous[zone],
                                                                     "")):
                kept[zone] = value
                continue
            print(f"zone/{zone}: moved")
            notes.setdefault(f"moved onto {base}", []).append(zone)
        backoff = {z for z in movers
                   if z not in held | at_base and host.backed_off(team, previous.get(z), squashes.get(f"zone/{z}"))}
        kept |= {z: previous[z] for z in backoff}
        marked = [z for z in unmoved if z in movers and z != published and z not in held | backoff]
        calls = [({f"zone/{z}": movers[z]}, z) for z in marked]
        rest = {f"zone/{z}": folder for z, folder in movers.items() if z not in {*marked, *held, *backoff, *at_base}}
        if published in backoff:
            _wait(notes, kept, rest, previous, unmoved)
        elif rest or not held | backoff:
            calls.append((rest, published))
        ours = _save_pending(path, kept, calls, {published, *unmoved}, previous)
        stopped = set()
        for call_folders, named in calls:
            named_key = f"zone/{named}" if named else None
            moves = host.codeteam_jj.move_zones(team.repo, base, call_folders, approved=approved,
                                                published=named_key,
                                                try_lock=host.hold_checked(team, [*call_folders, named_key], stopped))
            for key, move in moves.items():
                zone = key.removeprefix("zone/")
                mark = host.PUBLISHED_MARK if zone == named else ""
                report = (base, squashes.get(key), approved.get(key))
                move = host.paused_move(team, key, move, folders.get(zone))
                value = _kept_value(team, notes, key, move, previous.get(zone), mark, report, zone in stopped)
                if value:
                    kept[zone] = value
                if move.status == "moved" and key in unkept:
                    print(f"{key}: approval not re-recorded: {unkept[key]}"
                          + ("; the move left it pending" if move.squash == "pending" else ""))
                if move.status == "moved" and key in approved and move.squash in (None, "conflicted"):
                    host.recheck_moved_approval(team, key, base, squashes[key])
                if move.status != "moved":
                    continue
                host.carry_fixes(team, commits.get(key), move.squash_commit)
                if zone in folders and (stale := host.refresh_moved_zone(team, notes, zone, folders[zone],
                                                                         previous.get(zone), mark)):
                    kept[zone] = stale
                elif previous.get(zone) is not None:
                    notes.setdefault(f"moved onto {base}", []).append(zone)
        host.save_moves_record(path, kept, previous, ours=ours)
    finally:
        host.send_move_note(team, notes)


def _save_pending(path: Path, kept: dict, calls: list, marked: set, previous: dict) -> dict:
    """Save the record before the moves: kept as it stands, plus every zone in a call as "failed-after-publish",
    PUBLISHED_MARK before it for a zone in marked; nothing is saved when no zone is in a call. Returns the values this
    save left for those zones, so the final save takes them as this call's own, not another writer's."""
    pending = {zone: (host.PUBLISHED_MARK if zone in marked else "") + "failed-after-publish"
               for call_folders, _ in calls for zone in (key.removeprefix("zone/") for key in call_folders)}
    if not pending:
        return {}
    record = kept | pending
    host.save_moves_record(path, record, previous)
    return {zone: record[zone] for zone in pending}


def _wait(notes: dict, kept: dict, rest: dict, previous: dict, unmoved: set) -> None:
    """Keep each zone of rest, waiting with the backed-off published zone: its previous value, or "later"
    (PUBLISHED_MARK before it when it is in unmoved), printed as not moved and added to notes as "not moved: busy",
    when it has none."""
    for zone in (key.removeprefix("zone/") for key in rest):
        kept[zone] = previous.get(zone, (host.PUBLISHED_MARK if zone in unmoved else "") + "later")
        host.note_move(notes, previous.get(zone), kept[zone], f"zone/{zone}: not moved: {_NOT_MOVED['later']}",
                       f"not moved: {_NOT_MOVED['later'].split(';')[0]}", zone)


def _kept_value(team: Team, notes: dict, key: str, move: codeteam_jj.ZoneMove, before: object, mark: str,
                report: tuple[str, str | None, str | None], held: bool) -> str | None:
    """The record value for key's move, mark (PUBLISHED_MARK or "") before it, or None when the zone leaves the
    record. A zone put off (busy: a held ZIT lock, and every zone while the published zone's is held; with `held`, a
    running landing holding its squash; kept as "later"), a paused zone whose receipt-only conflicts paused_move
    settled (kept as "settled"), a failure ("failed: <error>", the library's error) and a move ccwuji refused
    ("refused@<key>: <error>", ccwuji's text, key from refused_key) are printed and added to notes
    (as "not moved: <reason up to its first ';'>", "failed: <error>" or "refused by ccwuji: <error>") only when
    `before` (the previous record's value) is not that value, and touch no approval. A conflicted move is kept and
    printed under the same rule, with nothing in notes: it goes to report_moved_zone at every pass, which sends the
    coordinator's REQUEST once per set of conflicted commits (a new set keeps the same value here). A moved zone leaves
    the record, is printed (with its conflicts noted) and goes to report_moved_zone, with nothing in notes here:
    move_zones_onto adds its "moved onto <base>" note after the zone's folder refresh. report_moved_zone gets
    `report`."""
    zone = key.removeprefix("zone/")
    if move.status == "moved":
        print(f"{key}: moved"
              + (", with conflicts" if move.conflicts or move.squash == "conflicted" else "")
              + (f"; the squash is pending: {move.error}" if move.error is not None else ""))
        host.report_moved_zone(team, key, move, *report)
        return None
    if move.status == "failed":
        value = f"{mark}failed: {move.error}"
        host.note_move(notes, before, value, f"{key}: failed: {move.error}", f"failed: {move.error}", zone)
        return value
    if move.status == "refused":
        value = f"{mark}refused@{host.refused_key(team, report[1])}: {move.error}"
        host.note_move(notes, before, value, f"{key}: not moved: {_NOT_MOVED['held' if held else 'refused']}: "
                       f"{move.error}", f"refused by ccwuji: {move.error}", zone)
        return value
    value = mark + move.status
    reason = _NOT_MOVED['held' if held else move.status]
    if move.status != "conflicted":
        host.note_move(notes, before, value, f"{key}: not moved: {reason}", f"not moved: {reason.split(';')[0]}", zone)
        return value
    if before != value:
        print(f"{key}: not moved: {reason}")
    host.report_moved_zone(team, key, move, *report)
    return value


_NOT_MOVED = {"later": "busy; it moves at a later pass",
              "conflicted": "conflicts to resolve",
              "settled": "receipt-only conflicts settled; it moves at the next pass",
              "refused": "ccwuji refused it; it is tried again after a publish, a landing, or a change of its squash",
              "held": "a running landing holds its squash; it moves once that landing lets it go"}
