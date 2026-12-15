"""Retire for landing reviews."""
import datetime as dt
from pathlib import Path
from types import SimpleNamespace

from dan.landing.folders.changes import own_work_tree, uncommitted
from dan.landing.queue.commands import cmd_wo_retire
from dan.landing.queue.entries import entry_path
from dan.landing.shared.commands import git, now
from dan.landing.shared.findings import raise_security_findings, security_findings
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts

from .idle import git_last_activity
from .records import tree_record


def remove_finished_v54_trees(team, *, ports: LandingPorts) -> None:
    """Remove the git worktrees of finished v5.4 work orders (records without "workspace"): the tool's own folders of
    finished work (Bob, 2026-11-23). A landed or retired order's tree under <team.root>/wo is removed with git, or
    deleted when git's removal leaves the folder, and its record gets "tree_removed". A tree git cannot read as a
    work tree, or one with uncommitted changes (but untracked root test records), is kept, named on one line, with
    no "tree_removed"; so is one whose removal the file system refuses, or whose guard file cannot be read, and the
    pass goes on. A removed tree's security findings are raised to the orchestrator once its record is saved
    (raise_security_findings): removed without a join, so no publish files them; they are raised only. A live order
    another landing carried (not queued, idle past [land].idle_hours by git_last_activity, a commit of its own since
    its cut, and none of its commits off landing) is retired with reason "carried" through wo-retire, which raises its
    security findings itself; wo-retire's refusal keeps a tree with uncommitted changes, named on one line."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in ports.files.glob(team.dir / "wo", "*.json"):
        rec = _remove_finished_v54_trees_record(f, ports=ports)
        if rec is None:
            continue
        if f.name.endswith((".landed.json", ".retired.json")):
            try:
                _remove_finished_v54_trees_remove(team, f, rec, ports=ports)
            except OSError as ex:
                print(f"kept {rec['wo']}: {ex}")
        elif _remove_finished_v54_trees_carried(team, rec, limit, ports=ports):
            try:
                cmd_wo_retire(team, SimpleNamespace(wo=rec["wo"], force=False, reason="carried"), ports=ports)
            except OSError as ex:      # wo-retire's own file work (its record write or unlink)
                print(f"kept {rec['wo']}: {ex}")
            except SystemExit as ex:      # die() wrote its reason to stderr
                print(f"kept {rec['wo']}: wo-retire exit {ex.code}")


def _remove_finished_v54_trees_record(f, *, ports: LandingPorts):
    """The v5.4 record in `f` whose tree is still a folder, or None (also when it vanishes or is torn as it is read)."""
    rec = tree_record(f, ports=ports)
    if rec is None:
        return None
    return None if "workspace" in rec or not ports.files.is_dir(Path(rec["tree"])) else rec


def _remove_finished_v54_trees_remove(team, f, rec, *, ports: LandingPorts):
    """Remove a finished order's tree when it sits under <team.root>/wo, is not a symlink, and git reads it as a work
    tree with no uncommitted change, and record it in `f`, then raise its security findings, read before the removal;
    a tree kept for git, its changes or a guard file that cannot be read is named on one line."""
    tree = Path(rec["tree"])
    if ports.files.is_link(tree) or ports.files.resolve(team.root / "wo") not in ports.files.resolve(tree).parents:
        return
    # Its own work tree, not a parent repository's: a folder inside another repository would read that one's status.
    if not own_work_tree(ports, tree):
        print(f"kept {rec['wo']}: cannot check for changes in {tree}")
        return
    try:
        # A v5.4 record has no "paths", so every path in the tree counts.
        dirty = uncommitted(ports, rec, except_records=True)
    except SystemExit:      # git status failed; die() wrote why to stderr
        print(f"kept {rec['wo']}: cannot check for changes in {tree}")
        return
    if dirty:
        print(f"kept {rec['wo']}: uncommitted changes in {tree}")
        return
    try:
        findings = security_findings(ports, tree)
    except Exception as e:  # noqa: BLE001 — keep the tree on any unreadable guard result
        print(f"kept {rec['wo']}: its review findings cannot be read: {e}")
        return
    git(ports, team.repo, "worktree", "remove", "--force", "--force", str(tree), check=False)
    if ports.files.is_dir(tree):      # not (or no longer) a worktree git knows
        ports.files.remove_tree(tree)
    git(ports, team.repo, "worktree", "prune", check=False)
    rec["tree_removed"] = now(ports)
    save_record(ports, f, rec)
    raise_security_findings(team, rec, findings)


def _remove_finished_v54_trees_carried(team, rec, limit, *, ports: LandingPorts):
    """Whether a live order's commits were all carried onto landing by another landing, its tree idle past `limit`."""
    if "cut" not in rec or entry_path(team, rec["wo"], ports=ports):
        return False
    tree = Path(rec["tree"])
    last = git_last_activity(tree, ports=ports)[0]
    if last is None or ports.clock.now() - last <= limit:
        return False
    head = git(ports, tree, "log", "-1", "--format=%ct", check=False).stdout.strip()
    # Both times are whole seconds, so a commit made in the cut's own second still counts as the order's own.
    return float(head or 0) >= dt.datetime.fromisoformat(rec["cut"]).timestamp() and \
        not ports.unlanded_commits(str(tree), team.landing)
