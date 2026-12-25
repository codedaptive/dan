"""Ended for landing reviews."""
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.landing.checks.command import tool_check
from dan.landing.findings.counts import aware_time
from dan.landing.folders.changes import live_cwd_pid, uncommitted
from dan.landing.folders.clean_folder import CLEAN_FAILED
from dan.landing.folders.join import cmd_join
from dan.landing.folders.join_conflict import JoinConflict
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED
from dan.landing.landing.refusal_fault import refusal_fault
from dan.landing.shared.commands import CONFLICT, GATE, REFUSED, git, now
from dan.model.errors import JjError, ProcessError
from dan.ports.landing import LandingPorts

from .agent_workspace import agent_workspace
from .ended_disqualified import ended_disqualified
from .idle import git_last_activity
from .known_failure import known_failure
from .records import tree_record
from .tool_version import tool_version


def finish_ended_folders(team, *, ports: LandingPorts) -> None:
    """Finish idle live requests, leaving active or ambiguous work for its coordinator."""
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
    """Join eligible work, retire carried work and abandon clean empty folders."""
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
        if not ended_disqualified(team, rec, own, partial(git, ports, rec["tree"]), ports=ports):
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


def _head(ports, rec):
    return git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()


def _finish_ended_folders_join(team, rec, *, ports: LandingPorts):
    """Check and join unless a known failure's inputs are unchanged or the ZIT lock is held; retry tool faults."""
    try:
        inputs = {"head": _head(ports, rec),
                  "zone_tip": git(ports, rec["tree"], "rev-parse", rec["bookmark"]).stdout.strip(),
                  "tool": tool_version(ports, team, Path(rec["tree"]))}
        if rec.get("known_failure") and known_failure(rec, **inputs):
            return
        try:
            with ports.zit_lock(team.repo, rec["bookmark"], lock=ports.try_exclusive):
                pass
        except BlockingIOError:
            return
        if code := tool_check(ports, team, Path(rec["tree"]), rec["wo"], []):
            print(f"kept {rec['wo']}: tool-check exit {code}; its coordinator runs it")
            _remember(team, rec["wo"], "tool-check", code, inputs)
            return
        before = _head(ports, rec)
        try:
            cmd_join(ports, team, SimpleNamespace(wo=rec["wo"]))
        except SystemExit as ex:
            _join_exit(ports, team, rec, ex, before, inputs)
    except (JjError, ProcessError) as ex:
        reason = f"{type(ex).__name__}: {ex}"
        print(f"kept {rec['wo']}: tool fault: {reason}")
        refusal_fault(ports, rec["tree"], reason, 0)


def _join_exit(ports, team, rec, ex, before, inputs):
    code, wo = ex.code, rec["wo"]
    if code == CLEAN_FAILED:
        return
    text = f"kept {wo}: join exit {code}"
    if code == GATE and _head(ports, rec) == before:
        print(f"{text}: tool fault")
        return
    conflict = isinstance(ex, JoinConflict)
    paused = code == CONFLICT and not conflict
    print(f"{text}: not a conflict; retried when its HEAD, zone tip or tools change" if paused else text)
    if code == GATE or conflict:
        team.save_wo(team.wo(wo) | {"finish_moved": now(ports)})
    elif code in (1, CONFLICT, REFUSED, NOT_PUSHED):
        _remember(team, wo, "join", code, inputs)


def _remember(team, wo, step, code, inputs):
    team.save_wo(team.wo(wo) | {"known_failure": {"exit": code, "step": step, **inputs}})
