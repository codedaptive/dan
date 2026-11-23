"""move_zones: rebase every zone's work and folder onto the published origin, for codeteam_jj.move_zones."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _settle_moved(repo, folder, work, config, run):
    changes = host._jj(["log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, change_id ++ "\\n")'],
                       folder, config, run).stdout.split()
    if not changes:
        return {}
    # Resolving a parent can clear its descendants (jj-land-publish-hand1.log:390-396), so each change is checked again in turn.
    for change in changes:
        if host._state(folder, change, config, run) == "conflicted":
            host._union_step(repo, folder, change, config, run)
    commits = host._jj(["log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, commit_id ++ "\\n")'],
                       folder, config, run).stdout.split()
    return {commit: tuple(path for path, _ in host._conflict_lines(folder, commit, config, run)) for commit in commits}


def _squash_after_move(repo, folder, origin, zone, approved, config, run):
    # Returns (squash state, squash commit ID) for ZoneMove, and writes that commit to the zone's commit record when a
    # squash is out.
    squash_id = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if not squash_id:
        return None, None
    line = host._log(folder, f"present({squash_id}) ~ ::{origin}",
                     'commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"', config, run)
    fields = line.split()
    if not fields:
        # It reached origin, or is gone: no squash out.
        return None, None
    if len(fields) != 2 or fields[1] not in ("conflicted", "clean"):
        raise host.JjError(f"cannot read the squash {squash_id} from {line!r}")
    # The squash is still out, clean or conflicted, and the move may have rewritten it, so the commit record takes the
    # commit read now.
    host._record_commit(repo, zone, squash_id, fields[0])
    if fields[1] == "conflicted":
        return "conflicted", fields[0]
    if not approved:
        return "pending", fields[0]
    # Settled S-3: an empty interdiff means the approval stands for the moved squash.
    unchanged = not host._jj(["interdiff", "--from", approved, "--to", squash_id], folder, config, run).stdout.strip()
    return ("unchanged" if unchanged else "changed"), fields[0]


def _move_zone(repo, folder, origin, zone, approved, config, run):
    # Every command runs in the zone's folder so jj snapshots its unsaved edits before rewriting (jj-land-publish-hand1.log:336-356).
    # `@` is the folder's working copy, so a folder with no work of its own also lands on origin.
    squash_id = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if squash_id:
        # A divergent squash raises Divergent here, before the rebase below rewrites anything; read after the move
        # it would fail with the zone already moved.
        host._divergent._read_place(folder, squash_id, origin, config, run)
    work = f"{origin}..({zone} | @)"
    # A request folder's working copy on this work would be moved under its agent by rebase -s (jj-land-publish-hand1.log:336-361),
    # which §9.4 forbids; the zone moves at a later call, once its requests have joined.
    if host._log(folder, f"roots({work}):: & working_copies() ~ @", host._LIST_COMMITS, config, run).strip():
        return host.ZoneMove("requests", {}, None, None, None)
    host._jj(["rebase", "-s", f"roots({work})", "-o", origin], folder, config, run)
    conflicts = _settle_moved(repo, folder, work, config, run)
    if not host._log(folder, f"{origin}..{zone}", host._LIST_COMMITS, config, run).strip():
        # The zone has nothing of its own, so the move is forward (jj-land-publish-hand1.log:557-561).
        host._jj(["bookmark", "move", zone, "--to", origin], folder, config, run)
    squash_state, squash_commit = _squash_after_move(repo, folder, origin, zone, approved, config, run)
    return host.ZoneMove("moved", conflicts, squash_state, squash_commit, None)


def move_zones(repo, origin, folders, *, config, approved=None, run=None, try_lock=None, published=None) -> dict:
    """Rebase every zone's work and folder onto the published origin, zone by zone, in folders' order (SPEC v5.5 §9.2, §9.3).

    Under history "mr", published (the zone the landing just published, as "zone/<z>") is required, and one
    `mr after-publish <published> --move <z>...` moves it and every zone of folders whose ZIT lock is free, all locks
    held across the call; while published's lock is held every zone is "later" and mr does not run. A zone mr left in
    place is "conflicted" with the commit whose replay conflicts and its files; a zone whose folder mr refused or
    failed is "failed"; a zone answered moved with a squash out (the commit at refs/mortar/squash/<z>, when origin
    does not hold it) is re-squashed with rework, its squash "pending" without an approval, else "unchanged" or
    "changed" by `mr rereview`, or "conflicted" with the old squash commit and the files mr names, and None when mr
    has nothing to squash; a zone answered current is not re-squashed. Under jj, published is not used."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not all(folders):
        raise ValueError("a zone name is required")
    if host.history() == "mr":
        return host._mr_move_zones(repo, origin, folders, published, approved, config=config, run=run,
                                   try_lock=try_lock)
    host._jj_dir(repo)
    host.require_version(repo, config=config, run=run)
    moves = {}
    for zone, folder in folders.items():
        with (try_lock or host._try_exclusive)(host._zone_file(repo, host.ZIT_LOCK_PREFIX, zone, ".lock")) as held:
            if not held:
                moves[zone] = host.ZoneMove("later", {}, None, None, None)
                continue
            try:
                moves[zone] = _move_zone(repo, folder, origin, zone, (approved or {}).get(zone), config, run)
            except host.JjError as error:
                # One zone's failure is reported for it alone; the next zones still move.
                moves[zone] = host.ZoneMove("failed", {}, None, None, str(error))
    return moves
