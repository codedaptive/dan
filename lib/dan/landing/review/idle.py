"""Idle for landing reviews."""
from pathlib import Path

from dan.landing.folders.changes import own_work_tree
from dan.landing.shared.commands import git, now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.landing.shared.tracked_in_tree import tracked_in_tree
from dan.paths.build_output_dirs import BUILD_OUTPUT_DIRS
from dan.paths.clean_make_env import clean_make_env
from dan.paths.zone_clean_argv import zone_clean_argv
from dan.ports.landing import LandingPorts

from .records import tree_record


def git_last_activity(tree: Path, *, exact: bool = False, ports: LandingPorts) -> tuple[float | None, str | None]:
    """(epoch seconds of the tree's newest commit or edit, None) as git reads it, or (None, git's error) when git
    cannot read the tree. Edits are read from git's first 5000 changed paths, so a busier tree can look older than it
    is; with exact, such a tree gives (None, "more than 5000 changed paths") instead. Writes nothing."""
    head = git(ports, tree, "log", "-1", "--format=%ct", check=False)
    if head.returncode:
        return None, (head.stderr or head.stdout).strip()[:160]
    last = float(head.stdout.strip() or 0)
    # Newest edit: the files git sees as changed (ignored build output excluded), never a walk of the tree
    # (problem 27, 2026-11-08: moot's migrated request trees took 3 h 20 min to walk and held every landing).
    newest = 0.0
    lines = git(ports, tree, "status", "--porcelain", "--untracked-files=all", check=False).stdout.splitlines()
    if exact and len(lines) > 5000:
        return None, "more than 5000 changed paths"
    for line in lines[:5000]:
        try:
            newest = max(newest, ports.files.info(tree / line[3:].split(" -> ")[-1].strip('"')).mtime)
        except OSError:
            newest = ports.clock.now()
    return max(last, newest), None


def clean_idle(team, *, ports: LandingPorts):
    """A work order tree, or a zone folder (<team.root>/zwt/<zone>), with no commit and no edit for [land].idle_hours
    (6) gets `make zone-clean` once; it builds again through the caches when its lead or its zone's next build comes
    back. Each is judged by git_last_activity: a v5.5 request folder (a record with "workspace") and a zone folder are
    skipped quietly when git cannot say, and any other tree git cannot read is skipped and told to the orchestrator
    once. A due tree that is not its own work tree's top is skipped and named, since zone-clean would clean the
    enclosing work tree. A zone folder has no record: it is cleaned under its zone's ZIT lock taken without waiting, so
    never while its ZITs run, and skipped until the next pass while the lock is held."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in ports.files.glob(team.dir / "wo", "*.json"):
        rec = _clean_idle_record(f, ports=ports)
        if rec is None:
            continue
        tree = Path(rec["tree"])
        last, failure = git_last_activity(tree, ports=ports)
        if last is None and "workspace" not in rec:
            _clean_idle_note_not_git(team, rec, f, tree, failure, ports=ports)
        if last is not None:
            _clean_idle_if_idle(team, rec, tree, last, limit, ports=ports)
    _clean_idle_zone_folders(team, limit, ports=ports)


def _clean_idle_record(f, *, ports: LandingPorts):
    """The live, not yet cleaned work order record in `f` whose tree exists, or None."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    rec = tree_record(f, ports=ports)
    if rec is None:
        return None
    return None if rec.get("cleaned") or not ports.files.is_dir(Path(rec["tree"])) else rec


def _clean_idle_note_not_git(team, rec, f, tree, failure, *, ports: LandingPorts):
    """Tell the orchestrator once that a work order's tree is not a git work tree (codeteam-jj #4406, D497: a folder
    left holding only .codegraph/ made the git call end queue-run, and launchd restarted it into the same exit)."""
    if rec.get("not_a_git_tree"):
        return
    rec["not_a_git_tree"] = now(ports)
    team.save_wo(rec)
    team.notify(seat_recipient(team.m, "orc"), "NOTE",
                f"Work order {rec.get('wo', f.stem)}: its tree {tree} is not a git work tree ({failure}), so the "
                "landing runner's idle clean skips it. Move the folder aside, or retire the work order.")


def _clean_idle_if_idle(team, rec, tree, last, limit, *, ports: LandingPorts):
    """Clean a work order's tree when it is due, and record it."""
    if _clean_idle_make(tree, last, limit, ports=ports):
        rec["cleaned"] = now(ports)
        team.save_wo(rec)


def _clean_idle_zone_folders(team, limit, *, ports: LandingPorts):
    """Clean each zone folder that is due, under its zone's ZIT lock taken without waiting."""
    zones = team.root / "zwt"
    if not ports.files.is_dir(zones):
        return
    for folder in ports.files.glob(zones, "*"):
        if not ports.files.is_dir(folder):
            continue
        last = git_last_activity(folder, ports=ports)[0]
        if last is None:
            continue
        try:
            with ports.zit_lock(team.repo, f"zone/{folder.name}", lock=ports.try_exclusive):
                _clean_idle_make(folder, last, limit, ports=ports)
        except BlockingIOError:      # the zone's ZITs hold the lock: its build output is in use
            continue


def _clean_idle_make(tree, last, limit, *, ports: LandingPorts):
    if ports.clock.now() - last <= limit or not any(
            ports.files.exists(tree / d) and not tracked_in_tree(ports, tree, d) for d in BUILD_OUTPUT_DIRS):
        return False
    if not own_work_tree(ports, tree):
        ports.emit(f"idle clean: skipped {tree}: not its own work tree")
        return False
    ports.proc.run(zone_clean_argv(tree, ports.here.parent), cwd=str(tree),
                   env=clean_make_env(ports.child_env()), stdin=None)
    return True
