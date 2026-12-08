# finish_ended_folders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finish_ended_folders(team: Team) -> None:
    """Join or abandon each request folder whose lead has ended without joining. No lead pid is recorded for a request
    folder, so a lead has ended when its folder is idle past [land].idle_hours (6) by folder_last_activity's exact
    reading; a folder it cannot read (git cannot, or lists more than 5000 changed paths) is left. A folder with a
    commit of its own past its zone and no uncommitted change but the zone tool's test records is joined, unless its
    zone's ZIT lock is held (its ZITs are running): then it waits for the next pass. A join that exits (3 rebased onto
    a moved zone; 2 conflicted) leaves the folder, named on one line. A join that rebased marks the live record
    "finish_moved", since the request's tests run again (G1) before it joins: a later pass leaves a marked folder,
    named on one line, and never joins or abandons it. A folder with uncommitted changes (but the zone tool's test
    records) is left, its record live, named on one line, whether or not it has commits of its own. A folder with no
    commit of its own and no uncommitted change is removed and its record retired as "abandoned". A removal jj, the
    tool or the file system refuses leaves the folder, named on one line, and the pass goes on. Sends no message.
    Live v5.5 records only, never a joined or held one, nor one carrying the set keys of a landing set still open.
    Under history "ccwuji" a record in a landing set is left, named on one line, since zone_set refuses its set
    (exit 2), and the pass goes on to the next folders."""
    limit = float(team.c("idle_hours", 6)) * 3600
    cfg = None
    for f in (team.dir / "wo").glob("*.json"):
        rec = _finish_ended_folders_record(team, f)
        if rec is None:
            continue
        cfg = cfg or jj_config(team)
        last = folder_last_activity(Path(rec["tree"]), cfg, exact=True)
        if last is None or time.time() - last <= limit:
            continue
        try:
            _finish_ended_folders_finish(team, rec, cfg)
        except (codeteam_jj.JjError, OSError) as ex:
            print(f"kept {rec['wo']}: {ex}")
        except SystemExit as ex:      # die() wrote its reason to stderr
            print(f"kept {rec['wo']}: exit {ex.code}")


def _finish_ended_folders_record(team, f):
    """The live request folder record in `f` that may be finished, or None (also when it vanishes or is torn as it
    is read: retired or being written). A record carrying v55_set waits while its zone's set is that set and open;
    under history "ccwuji" zone_set refuses any set (die, exit 2), so that record is left, named on one line."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    try:
        rec = json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None
    if "workspace" not in rec or any(rec.get(k) for k in ("joined", "held")):
        return None
    if rec.get("v55_set"):
        try:
            landing_set = zone_set(team, rec["zone"])
        except SystemExit as ex:      # die() wrote its reason to stderr
            print(f"kept {rec['wo']}: exit {ex.code}")
            return None
        if landing_set and landing_set["name"] == rec["v55_set"] and not set_published(team, landing_set):
            return None
    return rec if Path(rec["tree"]).is_dir() else None


def _finish_ended_folders_finish(team, rec, cfg):
    """Join an ended folder's committed work, leave one holding uncommitted changes, and abandon one holding neither;
    a folder an earlier pass's join rebased is left."""
    if rec.get("finish_moved"):
        print(f"kept {rec['wo']}: rebased onto its zone; its tests run again before it joins")
        return
    dirty = uncommitted(rec, except_records=True)
    own = _finish_ended_folders_own(rec, cfg)
    if own and dirty:
        print(f"kept {rec['wo']}: commits and uncommitted changes")
    elif own:
        _finish_ended_folders_join(team, rec)
    elif dirty:
        print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
    else:
        remove_request_tree(team, rec, cfg)
        retire_request(team, rec, "abandoned")


def _finish_ended_folders_own(rec, cfg):
    """The ids of the folder's own commits past its zone, "" when it has none. A folder cut in an ended set sits on
    its partner merge: merge_parents' commits are not its own. Under history "ccwuji" the folder is a plain git
    worktree and its last commit is HEAD."""
    since = [rec["bookmark"], *rec.get("merge_parents", [])]
    if codeteam_jj.history() == "ccwuji":
        return git(rec["tree"], "rev-list", "HEAD", "--not", *since).stdout.strip()
    # --ignore-working-copy: a snapshot would rewrite the working-copy change of a folder this pass may keep and
    # auto-track its new files; @- is the same either way, and uncommitted's git read already saw the uncommitted edits.
    return codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", f"({'|'.join(since)})..@-",
                            "-T", "commit_id"], rec["tree"], cfg, None).stdout.strip()


def _finish_ended_folders_join(team, rec):
    """Join the folder onto its zone when the zone's ZIT lock is free; a join that exits is named on one line, and one
    that rebased (GATE) marks the live record "finish_moved"."""
    try:
        # A probe, released before the join: cmd_join takes this lock itself, waiting, and it is not re-entrant. A ZIT
        # that starts between the probe and the join makes that join wait for it.
        with codeteam_jj.zit_lock(team.repo, rec["bookmark"], lock=try_exclusive):
            pass
    except BlockingIOError:      # the zone's ZITs hold the lock: the next pass tries again
        return
    try:
        cmd_join(team, SimpleNamespace(wo=rec["wo"]))
    except SystemExit as ex:
        print(f"kept {rec['wo']}: join exit {ex.code}")
        if ex.code == GATE:
            moved = team.wo(rec["wo"])      # re-read: cmd_join saved the record with its new zone_boundary
            moved["finish_moved"] = now()
            team.save_wo(moved)
