"""move_zones: rebase every zone's work and folder onto the published origin, for codeteam_jj.move_zones."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _settle_moved(repo, folder, work, config, run):
    # work is a revset: a zone's moved work. Returns {commit ID: paths still conflicted after the union step}, oldest
    # commit first.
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


def _clean_closed(folder, zone, names, config, run):
    # Returns the revset suffix that drops each clean named workspace's working copy from the blocking read.
    # Clean: the workspace holds no non-empty commit the zone bookmark does not, its working copy included, as jj last
    # recorded it. The read runs in the zone folder, so the named workspace is not snapshotted: edits on its disk since
    # its last jj command are the caller's to vouch for (land's join checks for uncommitted changes).
    suffix = ""
    for name in sorted(names):
        ws = host._revset_string(name)
        if not host._log(folder, f"::present({ws}@) ~ ::{zone} ~ empty()", host._LIST_COMMITS, config, run).strip():
            suffix += f" ~ present({ws}@)"
    return suffix


def _move_zone(repo, folder, origin, zone, approved, closed, config, run):
    # Every command runs in the zone's folder so jj snapshots its unsaved edits before rewriting (jj-land-publish-hand1.log:336-356).
    # `@` is the folder's working copy, so a folder with no work of its own also lands on origin.
    # origin is read once, so the rebase, the forward check and the squash read see the same commit even if another
    # lane publishes meanwhile.
    pinned = host._log(folder, origin, host._LIST_COMMITS, config, run).split()
    if len(pinned) != 1:
        raise host.JjError(f"origin {origin} is not one commit: {pinned}")
    origin = pinned[0]
    squash_id = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if squash_id:
        # A divergent squash raises Divergent here, before the rebase below rewrites anything; read after the move
        # it would fail with the zone already moved. The approval decides which copy, if any, its hint names to drop.
        host._divergent._read_place(folder, squash_id, origin, config, run, approved=approved)
    work = f"{origin}..({zone} | @)"
    # A request folder's working copy on this work would be moved under its agent by rebase -s (jj-land-publish-hand1.log:336-361),
    # which §9.4 forbids. A named clean workspace's working copy is left out: it holds nothing the zone lacks, and the
    # rebase -s below moves it with the zone, which leaves that workspace stale (its folder no longer matches its
    # working-copy commit) for the caller to remove. Unnamed or unclean ones still put the zone off until they have joined.
    blocking = f"roots({work}):: & working_copies() ~ @{_clean_closed(folder, zone, closed, config, run)}"
    if host._log(folder, blocking, host._LIST_COMMITS, config, run).strip():
        return host.ZoneMove("requests", {}, None, None, None)
    # SPEC v5.5 §9 step 3: a move is refused before anything is rewritten only when a commit it would move is already
    # conflicted or its tree holds a .jjconflict-* path, naming the files to resolve. Conflicts the move brings are
    # recorded by jj in the commits that hold them, and the zone moves all the same.
    refusal = host._move_refusal(repo, folder, work, config, run)
    if refusal:
        return host.ZoneMove("conflicted", refusal, None, None, None)
    host._jj(["rebase", "-s", f"roots({work})", "-o", origin], folder, config, run)
    conflicts = _settle_moved(repo, folder, work, config, run)
    if not host._log(folder, f"{origin}..{zone}", host._LIST_COMMITS, config, run).strip():
        # The zone has nothing of its own, so the move is forward (jj-land-publish-hand1.log:557-561).
        host._jj(["bookmark", "move", zone, "--to", origin], folder, config, run)
    squash_state, squash_commit = _squash_after_move(repo, folder, origin, zone, approved, config, run)
    return host.ZoneMove("moved", conflicts, squash_state, squash_commit, None)


def move_zones(repo, origin, folders, *, config, approved=None, run=None, try_lock=None, published=None,
               closed=None) -> dict:
    """Rebase every zone's work and folder onto the published origin, zone by zone, in folders' order (SPEC v5.5 §9.2, §9.3).

    Under history "ccwuji", published (the zone the landing just published, as "zone/<z>") is required, and one
    `ccwuji after-publish <published> --move <z>...` moves it and every zone of folders whose ZIT lock is free, all
    locks held across the call; while published's lock is held every zone is "later" and ccwuji does not run. A zone
    ccwuji left in place is "conflicted" with the commit whose replay conflicts and its files; a zone whose folder
    ccwuji refused or failed is "failed"; a zone answered moved with a squash out (the commit at refs/wuji/squash/<z>,
    when origin does not hold it) is re-squashed with rework, its squash "pending" without an approval, else "unchanged" or
    "changed" by `ccwuji rereview`, or "conflicted" with the old squash commit and the files ccwuji names, and None when
    ccwuji has nothing to squash; a zone answered current is re-squashed the same way only when its squash's parent is
    not origin's commit, so a squash made on origin's commit (its parent is origin's commit) keeps its approval, and
    one whose approval is for another commit gets only `ccwuji rereview` of the approved commit against it. Nothing
    waits: when after-publish answers busy every zone is "later", and a busy rereview leaves its zone "later", for the
    next pass; a busy rework squash is "failed" like any rework error. after-publish failing because a request folder
    it walked has vanished is called again once at once, and a second such failure leaves each zone in the call "failed" with
    ccwuji's error, which names the folder. Under jj, published is not used.

    Under jj, each zone's move reads origin's commit once and moves onto that commit. A zone is "later" while its ZIT
    lock is held, "requests" while a request folder's working copy sits on its work, and "failed" with jj's error. A
    zone is "conflicted", left where it was (bookmark, working copy, tree), only when a commit the move would carry is
    already conflicted or its tree holds a path with a segment starting .jjconflict-; conflicts then maps each such
    commit, oldest first, to its conflicted paths and the .jjconflict-* paths it brought in, the files the zone must
    resolve (SPEC v5.5 §9 step 3). A zone whose commits settle conflicted on origin after the union step is "moved",
    and conflicts maps each commit still conflicted, as it is after the move, oldest first, to its conflicted paths;
    a "moved" zone that settled clean has no conflicts.

    Under jj, closed maps a zone of folders to the jj workspace names to treat as closed (a zone's value None or
    missing: no names): a named workspace that holds no non-empty commit the zone lacks, as jj last recorded it, no
    longer puts its zone off as "requests". Under "ccwuji", closed is ignored and the ccwuji call is the same with or
    without it: `ccwuji after-publish` takes no folder argument."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not all(folders):
        raise ValueError("a zone name is required")
    if host.history() == "ccwuji":
        return host._ccwuji_move_zones(repo, origin, folders, published, approved, config=config, run=run,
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
                moves[zone] = _move_zone(repo, folder, origin, zone, (approved or {}).get(zone),
                                         (closed or {}).get(zone) or (), config, run)
            except host.JjError as error:
                # One zone's failure is reported for it alone; the next zones still move.
                moves[zone] = host.ZoneMove("failed", {}, None, None, str(error))
    return moves
