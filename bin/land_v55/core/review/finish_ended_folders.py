# finish_ended_folders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finish_ended_folders(team: Team) -> None:
    """Join or abandon each request folder whose lead has ended without joining. No lead pid is recorded for a request
    folder, so a lead has ended when its folder is idle past [land].idle_hours (6), idle running from the later of
    git_last_activity's exact reading and the record's cut time: a folder still at its base is not started, rather
    than ended, until idle_hours past its cut. A folder git cannot read (or that lists more than 5000 changed paths)
    is left. A folder with a live process whose working directory is inside it is kept, named on one line. A folder
    with a commit of its own past its zone and no uncommitted change but the zone tool's test records is joined,
    unless its zone's ZIT lock is held (its ZITs are running): then it waits for the next pass. Before the join
    tool-check runs in the folder (tool_check); a non-zero exit leaves the folder, named on one line, with no join and
    no "finish_moved" mark. A join that exits (3 rebased onto a moved zone; 2 conflicted) leaves the folder, named on
    one line. A join that rebased marks the live record "finish_moved", since the request's tests run again (G1)
    before it joins: a later pass leaves a marked folder, named on one line, and never joins or abandons it. A folder with uncommitted changes (but the zone tool's
    test records) is left, its record live, named on one line, whether or not it has commits of its own. A folder with
    no commit of its own and no uncommitted change is removed and its record retired as "abandoned". A removal the
    library, the tool or the file system refuses, or an lsof that is missing or times out, leaves the folder, named on
    one line, and the pass goes on. Sends no message. Live v5.5 records only, never a joined or held one. A record
    carrying v55_set, or whose request has partners (request_partners), is left, named on one line, since its own
    commits cannot be told from its partners' there, and the pass goes on to the next folders."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in (team.dir / "wo").glob("*.json"):
        rec = _finish_ended_folders_record(team, f)
        if rec is None:
            continue
        last = git_last_activity(Path(rec["tree"]), exact=True)[0]
        cut = aware_time(rec.get("cut"))
        if last is not None and cut is not None:
            last = max(last, cut.timestamp())
        if last is None or time.time() - last <= limit:
            continue
        try:
            _finish_ended_folders_finish(team, rec)
        except (codeteam_jj.JjError, OSError, subprocess.TimeoutExpired) as ex:
            print(f"kept {rec['wo']}: {ex}")
        except SystemExit as ex:      # die() wrote its reason to stderr
            print(f"kept {rec['wo']}: exit {ex.code}")


def _finish_ended_folders_record(team, f):
    """The live request folder record in `f` that may be finished, or None (also when it vanishes or is torn as it
    is read: retired or being written). A record carrying v55_set, or whose request has partners (request_partners),
    is left, named on one line: its folder holds its partners' commits beside its own, which rev-list cannot tell
    apart."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    try:
        rec = json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None
    if "workspace" not in rec or any(rec.get(k) for k in ("joined", "held")):
        return None
    if not Path(rec["tree"]).is_dir():
        return None
    if rec.get("v55_set") or request_partners(team, rec["zone"], rec["wo"]):
        print(f"kept {rec['wo']}: in a landing set, its partners' commits beside its own")
        return None
    return rec


def _finish_ended_folders_finish(team, rec):
    """Join an ended folder's committed work, leave one holding uncommitted changes, and abandon one holding neither;
    a folder an earlier pass's join rebased is left, and so is one a live process works in (live_cwd_pid)."""
    if rec.get("finish_moved"):
        print(f"kept {rec['wo']}: rebased onto its zone; its tests run again before it joins")
        return
    pid = live_cwd_pid(Path(rec["tree"]))
    if pid:
        print(f"kept {rec['wo']}: a live process (pid {pid}) works in {rec['tree']}")
        return
    dirty = uncommitted(rec, except_records=True)
    own = _finish_ended_folders_own(rec)
    if own and dirty:
        print(f"kept {rec['wo']}: commits and uncommitted changes")
    elif own:
        _finish_ended_folders_join(team, rec)
    elif dirty:
        print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
    else:
        remove_request_tree(team, rec)
        retire_request(team, rec, "abandoned")


def _finish_ended_folders_own(rec):
    """The ids of the folder's own commits past its zone, "" when it has none: the folder is a git worktree and its
    last commit is HEAD. A folder cut in an ended set sits on its partner merge: merge_parents' commits are not its
    own."""
    return git(rec["tree"], "rev-list", "HEAD", "--not", rec["bookmark"], *rec.get("merge_parents", [])).stdout.strip()


def _finish_ended_folders_join(team, rec):
    """Join the folder onto its zone when the zone's ZIT lock is free and tool-check passes in it (tool_check, which
    records the pass the join's gate reads); a failing tool-check or a join that exits is named on one line, and a join
    that rebased (GATE) marks the live record "finish_moved"."""
    try:
        # A probe, released before the join: cmd_join takes this lock itself, waiting, and it is not re-entrant. A ZIT
        # that starts between the probe and the join makes that join wait for it.
        with codeteam_jj.zit_lock(team.repo, rec["bookmark"], lock=try_exclusive):
            pass
    except BlockingIOError:      # the zone's ZITs hold the lock: the next pass tries again
        return
    code = tool_check(team, Path(rec["tree"]), rec["wo"], [])
    if code:
        print(f"kept {rec['wo']}: tool-check exit {code}; its coordinator runs it")
        return
    try:
        cmd_join(team, SimpleNamespace(wo=rec["wo"]))
    except SystemExit as ex:
        print(f"kept {rec['wo']}: join exit {ex.code}")
        if ex.code == GATE:
            moved = team.wo(rec["wo"])      # re-read: cmd_join saved the record with its new zone_boundary
            moved["finish_moved"] = now()
            team.save_wo(moved)
