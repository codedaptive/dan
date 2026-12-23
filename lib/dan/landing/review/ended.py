"""Ended for landing reviews."""
from pathlib import Path
from types import SimpleNamespace

from dan.landing.checks.command import tool_check
from dan.landing.findings.counts import aware_time
from dan.landing.folders.changes import live_cwd_pid, uncommitted
from dan.landing.folders.join import cmd_join
from dan.landing.folders.join_conflict import JoinConflict
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import retire_request
from dan.landing.shared.commands import GATE, git, now
from dan.model.errors import JjError, ProcessError
from dan.ports.landing import LandingPorts

from .agent_workspace import agent_workspace
from .idle import git_last_activity
from .records import tree_record


def finish_ended_folders(team, *, ports: LandingPorts) -> None:
    """Join or abandon each request folder whose lead has ended without joining. No lead pid is recorded for a request
    folder, so a lead has ended when its folder is idle past [land].idle_hours (6), idle running from the later of
    git_last_activity's exact reading and the record's cut time: a folder still at its base is not started, rather
    than ended, until idle_hours past its cut. A folder git cannot read (or that lists more than 5000 changed paths)
    is left. The pass names each idle Claude agent worktree on one line and leaves its folder and record untouched.
    A folder with a live process whose working directory is inside it is kept, named on one line. A folder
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
    for f in ports.files.glob(team.dir / "wo", "*.json"):
        rec = _finish_ended_folders_record(team, f, ports=ports)
        if rec is None:
            continue
        last = git_last_activity(Path(rec["tree"]), exact=True, ports=ports)[0]
        cut = aware_time(rec.get("cut"))
        if last is not None and cut is not None:
            last = max(last, cut.timestamp())
        if last is None or ports.clock.now() - last <= limit:
            continue
        try:
            _finish_ended_folders_finish(team, rec, ports=ports)
        except (JjError, OSError, ProcessError, ports.timeout_error) as ex:
            print(f"kept {rec['wo']}: {ex}")
        except SystemExit as ex:
            print(f"kept {rec['wo']}: exit {ex.code}")


def _finish_ended_folders_record(team, f, *, ports: LandingPorts):
    """The live request folder record in `f` that may be finished, or None (also when it vanishes or is torn as it
    is read: retired or being written). A record carrying v55_set, or whose request has partners (request_partners),
    is left, named on one line: its folder holds its partners' commits beside its own, which rev-list cannot tell
    apart."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    rec = tree_record(f, ports=ports)
    if rec is None:
        return None
    if "workspace" not in rec or any(rec.get(k) for k in ("joined", "held")):
        return None
    if not ports.files.is_dir(Path(rec["tree"])):
        return None
    if rec.get("v55_set") or ports.request_partners(team, rec["zone"], rec["wo"]):
        print(f"kept {rec['wo']}: in a landing set, its partners' commits beside its own")
        return None
    return rec


def _finish_ended_folders_finish(team, rec, *, ports: LandingPorts):
    """Join an ended folder's committed work, leave one holding uncommitted changes, and abandon one holding neither;
    a folder an earlier pass's join rebased is left, and so is one a live process works in (live_cwd_pid)."""
    workspace = rec.get("workspace")
    if agent_workspace(workspace):
        print(f"skipped {rec['wo']}: a Claude agent worktree ({workspace}); queue-run neither proves nor removes it")
        return
    if rec.get("finish_moved"):
        print(f"kept {rec['wo']}: rebased onto its zone; its tests run again before it joins")
        return
    pid = live_cwd_pid(ports, Path(rec["tree"]))
    if pid:
        print(f"kept {rec['wo']}: a live process (pid {pid}) works in {rec['tree']}")
        return
    dirty = uncommitted(ports, rec, except_records=True)
    own = _finish_ended_folders_own(rec, ports=ports)
    if own and dirty:
        print(f"kept {rec['wo']}: commits and uncommitted changes")
    elif own:
        _finish_ended_folders_join(team, rec, ports=ports)
    elif dirty:
        print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
    else:
        remove_request_tree(ports, team, rec)
        retire_request(ports, team, rec, "abandoned")


def _finish_ended_folders_own(rec, *, ports: LandingPorts):
    """The ids of the folder's own commits past its zone, "" when it has none: the folder is a git worktree and its
    last commit is HEAD. A folder cut in an ended set sits on its partner merge: merge_parents' commits are not its
    own."""
    return git(ports, rec["tree"], "rev-list", "HEAD", "--not", rec["bookmark"], *rec.get("merge_parents", [])).stdout.strip()


def _finish_ended_folders_join(team, rec, *, ports: LandingPorts):
    """Join the folder onto its zone when the zone's ZIT lock is free and tool-check passes in it (tool_check, which
    records the pass the join's gate reads); a failing tool-check or a join that exits is named on one line, and a join
    that exits with GATE and moved the folder's HEAD marks the live record "finish_moved"."""
    try:
        with ports.zit_lock(team.repo, rec["bookmark"], lock=ports.try_exclusive):
            pass
    except BlockingIOError:
        return
    code = tool_check(ports, team, Path(rec["tree"]), rec["wo"], [])
    if code:
        print(f"kept {rec['wo']}: tool-check exit {code}; its coordinator runs it")
        return
    before = git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()
    try:
        cmd_join(ports, team, SimpleNamespace(wo=rec["wo"]))
    except SystemExit as ex:
        print(f"kept {rec['wo']}: join exit {ex.code}")
        if isinstance(ex, JoinConflict) or (ex.code == GATE and git(
                ports, rec["tree"], "rev-parse", "HEAD").stdout.strip() != before):
            moved = team.wo(rec["wo"])
            moved["finish_moved"] = now(ports)
            team.save_wo(moved)
