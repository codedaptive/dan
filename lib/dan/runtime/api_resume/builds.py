from __future__ import annotations

from dan.runtime.lanes import Lanes
from dan.runtime.output import Output

import contextlib
from collections.abc import Iterator
from pathlib import Path

from dan.manifest.landing import land_v55
from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.activity import (
    _build_dirs,
    _last_activity,
    _someone_inside,
    _unit_open,
    _worktrees,
)
from dan.runtime.api_resume.settings import (
    BUILD_IDLE_HOURS,
    REQUEST_BUILD_IDLE_HOURS,
)
from dan.runtime.storage import discard


def _merged_idle_unit(session: Session, t, team, path: Path, rp: str, lane, branch: str, locked: bool, units: bool, cutoff: float) -> bool:
    """True when units are swept and the tree is an unlocked, closed unit outside .claude/worktrees on a branch, with its
    lane's standing worktree present (_unit_candidate), that branch is merged into the standing worktree's HEAD, and
    the tree has no tracked changes and has been idle since cutoff."""
    # A unit worktree in a lane folder whose branch is in the lane's standing worktree. With that worktree
    # absent there is nothing to merge into, and the unit is swept like any other tree, for build output only.
    ports = session.ports
    swt = Lanes.lane_wt(session, t, lane, team["lanes"][lane]) if lane else None
    if not _unit_candidate(ports, team, swt, rp, branch, locked, units):
        return False
    ancestry = ports.proc.capture(['git', '-C', str(swt), 'merge-base', '--is-ancestor', branch, 'HEAD'])
    # 0 is an ancestor and 1 is not; any other code is git failing, as in a lane folder that is not a worktree.
    if ancestry.returncode not in (0, 1):
        Output.say_line(session, f"{lane}: {ancestry.stderr.strip()}")
    merged = ancestry.returncode == 0
    clean = not ports.proc.capture(['git', '-C', rp, 'status', '--porcelain', '--untracked-files=no']).stdout.strip()
    return merged and clean and _last_activity(ports, path) < cutoff


def _unit_candidate(ports: RuntimePorts, team, swt: Path | None, rp: str, branch: str, locked: bool, units: bool) -> bool:
    """True when units are swept and the tree is an unlocked, closed unit outside .claude/worktrees on a branch, with
    its lane's standing worktree present to check the branch against."""
    return bool(units and swt and ports.files.is_dir(swt) and branch and not locked and "/.claude/worktrees/" not in rp
                and not _unit_open(team, branch))


def _remove_merged_unit(session: Session, t, team, path: Path, rp: str, lane, branch: str, locked: bool, units: bool, cutoff: float, dry_run: bool) -> bool:
    """Remove a unit worktree that _merged_idle_unit picks (merged into its lane's standing worktree, no tracked
    changes, idle since cutoff) with its branch, or say it would on a dry run. False when the tree is not such a unit;
    the caller then clears its idle build output, a zone tree's only while its ZIT lock is free. True otherwise, so the
    caller moves on: after the dry-run line, or after clearing the unit's build output and asking git to remove it,
    even when git refuses (the unit then stays, its build output cleared as far as rmtree could clear it, and nothing is
    said)."""
    ports = session.ports
    if not _merged_idle_unit(session, t, team, path, rp, lane, branch, locked, units, cutoff):
        return False
    if dry_run:
        Output.say_line(session, f"{lane}: would remove merged unit worktree {path.name}")
        return True
    for d in _build_dirs(ports, path):
        discard(ports.files, d)
    r = ports.proc.capture(['git', '-C', str(t.repo), 'worktree', 'remove', '--force', rp])
    if r.returncode == 0:
        ports.proc.run(['git', '-C', str(t.repo), 'branch', '-D', branch], stdin=None)
        Output.say_line(session, f"{lane}: removed merged unit worktree {path.name}")
    return True


@contextlib.contextmanager
def _zone_zit_free(ports: RuntimePorts, t, zone: str) -> Iterator[bool]:
    """Hold the zone's ZIT lock if it is free, never waiting: yield True while holding it, False when another holder
    has it or the repository has no state folder. Only taking the lock is guarded, so an error raised in the caller's
    body is never read as a held lock."""
    from dan.model.errors import JjError

    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(ports.zit_try_lock(t.repo, f"zone/{zone}"))
        except JjError:
            yield False
        else:
            yield True


def sweep_builds_and_units(session: Session, t, team, dry_run: bool, builds_only: bool = False):
    """Remove unit worktrees idle for BUILD_IDLE_HOURS whose branch is in their lane's standing worktree (not on a
    v5.5 team), and build output in request, unit, v5.4 work order and v5.5 zone trees idle for
    REQUEST_BUILD_IDLE_HOURS; a zone tree's goes only while its ZIT lock is free, and the sweep holds that lock as it
    clears. Standing worktrees, snapshots and worktrees a process is working in are left as they are."""
    # Zone folders come from zone_folders: each lane's standing worktree, then, on a v5.5 team, each folder in
    # <worktree_root>/zwt/. All are compared resolved (macOS /var is /private/var).
    ports = session.ports
    zwt = ports.files.resolve(t.root / 'zwt')
    folders = [ports.files.resolve(p) for p in session.zone_folders(t, team["lanes"])]
    # The helper lists the lanes first, in team["lanes"] order, so zip pairs each standing worktree with its lane.
    standing = {str(p): n for p, n in zip(folders, team["lanes"]) if p.parent != zwt}
    zones = {p for p in folders if p.parent == zwt}
    lane_dirs = {str(ports.files.resolve(t.lane_dir(n))): n for n in team["lanes"]}
    # codeteam-land's work order trees, <worktree_root>/wo/<zone>/<wo>: v5.4's request worktrees. Only their build
    # output goes (moot #3885, 2026-11-11: 66 trees held 189 GB and the disk filled; the sweep had skipped them).
    wo_root = str(ports.files.resolve(t.root / 'wo')) + "/"
    cutoff = ports.clock.now() - BUILD_IDLE_HOURS * 3600
    # On a v5.5 team no unit is merged into a lane's standing worktree, whether or not one exists; its zone
    # folders are swept for build output only.
    units = not builds_only and not land_v55(t)
    for tr in _worktrees(ports, t.repo):
        listed = _listed(ports, tr, standing)
        if listed is None:
            continue
        path, locked, branch = listed
        placed = _placed(ports, path, lane_dirs, wo_root, zones)
        if placed is None:
            continue
        rp, lane, work_order, zone = placed
        try:
            _sweep_tree(session, t, team, path, rp, lane, work_order, zone, branch, locked, units, cutoff, dry_run)
        except (OSError, ValueError):
            continue


def _listed(ports: RuntimePorts, tr: dict, standing: dict) -> tuple[Path, bool, str] | None:
    """The worktree entry's path, locked flag and branch; None when the sweep skips it: its folder is missing, it is a
    standing worktree or bare, or its branch is a snapshot (snap/) or pin (pin/)."""
    path = Path(tr.get("worktree", ""))
    if not ports.files.is_dir(path) or str(ports.files.resolve(path)) in standing or tr.get("bare"):
        return None
    # A lead's worktree stays locked while the session that spawned it runs,
    # long after the lead returns; it keeps its files, and idle build output goes.
    locked = bool(tr.get("locked"))
    branch = str(tr.get("branch", "")).removeprefix("refs/heads/")
    if branch.startswith(("snap/", "pin/")):
        return None
    return path, locked, branch


def _placed(ports: RuntimePorts, path: Path, lane_dirs: dict, wo_root: str, zones: set) -> tuple[str, str | None, bool, str | None] | None:
    """The tree's resolved path, its lane, whether it is a work order tree, and its zone (set when it is one of the
    resolved zone folders in zones); None when it is outside the team's folders."""
    resolved = ports.files.resolve(path)
    rp = str(resolved)
    lane = next((n for d, n in lane_dirs.items() if rp.startswith(d + "/")), None)
    work_order = rp.startswith(wo_root)
    zone = resolved.name if resolved in zones else None
    if not lane and not work_order and not zone and "/.claude/worktrees/" not in rp:
        return None     # a worktree outside the team's folders belongs to someone else
    return rp, lane, work_order, zone


def _sweep_tree(session: Session, t, team, path: Path, rp: str, lane, work_order: bool, zone, branch: str, locked: bool,
                units: bool, cutoff: float, dry_run: bool) -> None:
    """Leave the tree when a process is working in it; else remove it as a merged unit, or clear its idle build
    output."""
    ports = session.ports
    if _someone_inside(ports, path):
        return
    if _remove_merged_unit(session, t, team, path, rp, lane, branch, locked, units, cutoff, dry_run):
        return
    # A zone's build output goes only under its ZIT lock, so it is never cleared under a running ZIT.
    with _zone_zit_free(ports, t, zone) if zone else contextlib.nullcontext(True) as free:
        if free:
            label = f"zone {zone}" if zone else lane or ("work order" if work_order else "request")
            _clear_idle_builds(session, path, label, dry_run)


def _clear_idle_builds(session: Session, path: Path, label: str, dry_run: bool) -> None:
    """Clear the worktree's build output once it has been idle for REQUEST_BUILD_IDLE_HOURS."""
    ports = session.ports
    if _last_activity(ports, path) < ports.clock.now() - REQUEST_BUILD_IDLE_HOURS * 3600:
        for d in _build_dirs(ports, path):
            Output.say_line(session, f"{label}: {'would clear' if dry_run else 'cleared'} {d.relative_to(path)} in {path.name}")
            if not dry_run:
                discard(ports.files, d)
