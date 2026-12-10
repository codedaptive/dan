from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_zones_onto(team: Team, base: str, zones: list[str], published: str | None = None) -> None:
    """§9.2-9.3: move each of these zones that has a folder onto base and act on each result. `published` is the bare
    name of the zone just published (None when none is known); the main move_zones call names it as "zone/<published>"
    (None for None). A zone other than `published` that the previous record marks as published and not moved
    (unmoved_published: a failed publish's moves, or mark_published_moves for a batch's member zones) is moved first,
    alone, in a call that names it as the published zone; the main call holds every other zone with a folder, except a
    held or backed-off one (next). A zone with a folder whose squash a running landing holds (held_zones) is in no call
    and not widened: it is kept as "later", with PUBLISHED_MARK when it is `published` or marked, and printed under the
    same rule, until the landing lets it go. Every call passes move_zones a try_lock (hold_checked): after a zone's ZIT
    lock it takes the zone's landing-hold lock and reads the landing record again, and puts the zone off when a running
    landing now holds its squash; such a zone is kept and printed as a held one is. The hold lock is held until
    move_zones returns; the folder widen, report_moved_zone and the messages come after it returns. Zones the library
    puts off (busy, kept as "later"), zones whose move the library left conflicted (kept as "conflicted", the zone left
    in place), zones ccwuji refused (kept as "refused@<key>: <error>") and zones whose move failed (kept as
    "failed: <error>") stay in MOVES_FILE for the next queue-run pass that gets past its restart and position checks;
    _kept_value says what each result prints and sends. A zone with a folder, not held, is backed off (backed_off)
    when its previous value is a refused move under the key it has now: it is in no call and keeps that value, with no
    print and no NOTE, until a new key puts it back in the calls. While `published` is backed off there is no main
    call (ccwuji's refusal names the published zone, and marks every zone of a call it refuses): each zone the main
    call would hold waits with it, keeping its previous value, or kept as "later" (PUBLISHED_MARK before it when
    marked) and printed when it has none (_wait). A published zone that has not moved is kept with PUBLISHED_MARK
    before the value it would otherwise have; every moved zone leaves the record, and its folder is widened to its
    zone's paths at the new base (widen_zone_folder, waiting while ccwuji's folders lock is busy). A zone with no folder
    that these zones name keeps a failure, a conflicted or refused move, or the mark (folderless_failures); the final
    save merges this call's values with other writers' (save_moves_record). Which zones have a folder, each zone's
    squash out and its approval are read once, before the moves. Before the first move the record is saved with every
    zone in a call as "failed-after-publish", with PUBLISHED_MARK when it is `published` or marked (_save_pending), so
    a command that dies mid-moves leaves them for retry_zone_moves; the final save counts those values as its own."""
    path = team.dir / host.MOVES_FILE
    previous = host.moves_record(path)
    folders = {z: team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    squashes = {f"zone/{z}": change_id for z, folder in folders.items()
                if (change_id := host.codeteam_jj.squash_out(team.repo, folder, base, f"zone/{z}"))}
    approved = {key: commit for key, change_id in squashes.items()
                if (commit := host.approved_commit(team, key.removeprefix("zone/"), _commit(team, change_id)))}
    kept = host.folderless_failures(zones, set(folders), previous)
    unmoved = host.unmoved_published(previous)
    held = host.held_zones(team) & set(folders)
    for zone in held:
        value = (host.PUBLISHED_MARK if zone == published or zone in unmoved else "") + "later"
        if previous.get(zone) != value:
            print(f"zone/{zone}: not moved: {_NOT_MOVED['held']}")
        kept[zone] = value
    backoff = {z for z in folders
               if z not in held and host.backed_off(team, previous.get(z), squashes.get(f"zone/{z}"))}
    kept |= {z: previous[z] for z in backoff}
    marked = [z for z in unmoved if z in folders and z != published and z not in held | backoff]
    calls = [({f"zone/{z}": folders[z]}, z) for z in marked]
    rest = {f"zone/{z}": folder for z, folder in folders.items() if z not in {*marked, *held, *backoff}}
    if published in backoff:
        _wait(kept, rest, previous, unmoved)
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
            value = _kept_value(team, key, move, previous.get(zone), mark, report, zone in stopped)
            if value:
                kept[zone] = value
            if move.status == "moved":
                host.widen_zone_folder(team, zone, folders[zone], wait=True)
    host.save_moves_record(path, kept, previous, ours=ours)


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


def _commit(team: Team, change_id: str) -> str | None:
    """The squash's commit ID, for approved_commit to match an old-form approval; or None when it does not resolve to
    one (no squash, or more than one, carries the change), and then only the zone's own unpublished approval matches."""
    try:
        return host.codeteam_jj.resolve_revision(team.repo, change_id)[1]
    except host.codeteam_jj.JjError:
        return None


def _wait(kept: dict, rest: dict, previous: dict, unmoved: set) -> None:
    """Keep each zone of rest, waiting with the backed-off published zone: its previous value, or "later"
    (PUBLISHED_MARK before it when it is in unmoved), printed as not moved, when it has none."""
    for zone in (key.removeprefix("zone/") for key in rest):
        if zone not in previous:
            print(f"zone/{zone}: not moved: {_NOT_MOVED['later']}")
        kept[zone] = previous.get(zone, (host.PUBLISHED_MARK if zone in unmoved else "") + "later")


def _kept_value(team: Team, key: str, move: codeteam_jj.ZoneMove, before: object, mark: str,
                report: tuple[str, str | None, str | None], held: bool) -> str | None:
    """The record value for key's move, mark (PUBLISHED_MARK or "") before it, or None when the zone leaves the
    record. A zone not moved (busy: a held ZIT lock, and every zone while the published zone's is held; with `held`,
    a running landing holding its squash; or a conflicted move with conflicts to resolve) is kept, and printed only
    when `before` (the previous record's value) is not that value; a conflicted move goes to report_moved_zone at
    every pass, which sends its REQUEST once per set of conflicted commits. A
    failure ("failed: <error>", the library's error) and a move ccwuji refused ("refused@<key>: <error>", ccwuji's text,
    key from refused_key) are printed and sent to the orchestrator as a NOTE under the same rule, and touch no
    approval. A moved zone leaves the record, is printed (with its conflicts noted) and goes to
    report_moved_zone. report_moved_zone gets `report` (base, its squash out, its approved commit)."""
    if move.status == "moved":
        print(f"{key}: moved, with conflicts" if move.conflicts or move.squash == "conflicted" else f"{key}: moved")
        host.report_moved_zone(team, key, move, *report)
        return None
    if move.status == "failed":
        value = f"{mark}failed: {move.error}"
        if before != value:
            print(f"{key}: failed: {move.error}")
            team.notify(team.c("orchestrator", "orc"), "NOTE", f"move of {key} failed: {move.error}")
        return value
    if move.status == "refused":
        value = f"{mark}refused@{host.refused_key(team, report[1])}: {move.error}"
        if before != value:
            print(f"{key}: not moved: {_NOT_MOVED['held' if held else 'refused']}: {move.error}")
            team.notify(team.c("orchestrator", "orc"), "NOTE", f"move of {key} refused by ccwuji: {move.error}")
        return value
    value = mark + move.status
    if before != value:
        print(f"{key}: not moved: {_NOT_MOVED['held' if held else move.status]}")
    if move.status == "conflicted":
        # Every conflicted pass goes to report_moved_zone, which tells the coordinator once per set of conflicted
        # commits: a zone that stays conflicted with a new set keeps the same value here.
        host.report_moved_zone(team, key, move, *report)
    return value


_NOT_MOVED = {"later": "busy; it moves at a later pass",
              "conflicted": "conflicts to resolve",
              "refused": "ccwuji refused it; it is tried again after a publish, a landing, or a change of its squash",
              "held": "a running landing holds its squash; it moves once that landing lets it go"}
