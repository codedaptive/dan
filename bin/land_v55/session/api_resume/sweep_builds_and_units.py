from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_builds_and_units(t: Team, team, dry_run: bool, builds_only: bool = False):
    """Remove unit worktrees idle for BUILD_IDLE_HOURS whose branch is in their lane's standing worktree (not on a
    v5.5 team), and build output in request, unit, v5.4 work order and v5.5 zone trees idle for
    REQUEST_BUILD_IDLE_HOURS; a zone tree's goes only while its ZIT lock is free, and the sweep holds that lock as it
    clears. Standing worktrees, snapshots and worktrees a process is working in are left as they are."""
    # Zone folders come from land's zone_folders: each lane's standing worktree, then, on a v5.5 team, each folder in
    # <worktree_root>/zwt/. All are compared resolved (macOS /var is /private/var).
    zwt = (t.root / "zwt").resolve()
    folders = [p.resolve() for p in _zone_folders()(host, t, team["lanes"])]
    # The helper lists the lanes first, in team["lanes"] order, so zip pairs each standing worktree with its lane.
    standing = {str(p): n for p, n in zip(folders, team["lanes"]) if p.parent != zwt}
    zones = {p for p in folders if p.parent == zwt}
    lane_dirs = {str(t.lane_dir(n).resolve()): n for n in team["lanes"]}
    # codeteam-land's work order trees, <worktree_root>/wo/<zone>/<wo>: v5.4's request worktrees. Only their build
    # output goes (moot #3885, 2026-11-11: 66 trees held 189 GB and the disk filled; the sweep had skipped them).
    wo_root = str((t.root / "wo").resolve()) + "/"
    cutoff = host.time.time() - host.BUILD_IDLE_HOURS * 3600
    # On a v5.5 team no unit is merged into a lane's standing worktree, whether or not one exists; its zone
    # folders are swept for build output only.
    units = not builds_only and not host.land_v55(t)
    for tr in host._worktrees(t.repo):
        listed = _listed(tr, standing)
        if listed is None:
            continue
        path, locked, branch = listed
        placed = _placed(path, lane_dirs, wo_root, zones)
        if placed is None:
            continue
        rp, lane, work_order, zone = placed
        try:
            _sweep_tree(t, team, path, rp, lane, work_order, zone, branch, locked, units, cutoff, dry_run)
        except (OSError, ValueError):
            continue


def _listed(tr: dict, standing: dict) -> tuple[Path, bool, str] | None:
    """The worktree entry's path, locked flag and branch; None when the sweep skips it: its folder is missing, it is a
    standing worktree or bare, or its branch is a snapshot (snap/) or pin (pin/)."""
    path = host.Path(tr.get("worktree", ""))
    if not path.is_dir() or str(path.resolve()) in standing or tr.get("bare"):
        return None
    # A lead's worktree stays locked while the session that spawned it runs,
    # long after the lead returns; it keeps its files, and idle build output goes.
    locked = bool(tr.get("locked"))
    branch = str(tr.get("branch", "")).removeprefix("refs/heads/")
    if branch.startswith(("snap/", "pin/")):
        return None
    return path, locked, branch


def _zone_folders():
    """land's zone_folders, loaded by path: it is land's file, not one of session's FILES."""
    spec = host.importlib.util.spec_from_file_location(
        "zone_folders", host.TOOL_DIR / "bin" / "land_v55" / "zone_folders.py")
    module = host.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.zone_folders


def _placed(path: Path, lane_dirs: dict, wo_root: str, zones: set) -> tuple[str, str | None, bool, str | None] | None:
    """The tree's resolved path, its lane, whether it is a work order tree, and its zone (set when it is one of the
    resolved zone folders in zones); None when it is outside the team's folders."""
    resolved = path.resolve()
    rp = str(resolved)
    lane = next((n for d, n in lane_dirs.items() if rp.startswith(d + "/")), None)
    work_order = rp.startswith(wo_root)
    zone = resolved.name if resolved in zones else None
    if not lane and not work_order and not zone and "/.claude/worktrees/" not in rp:
        return None     # a worktree outside the team's folders belongs to someone else
    return rp, lane, work_order, zone


def _sweep_tree(t: Team, team, path: Path, rp: str, lane, work_order: bool, zone, branch: str, locked: bool,
                units: bool, cutoff: float, dry_run: bool) -> None:
    """Leave the tree when a process is working in it; else remove it as a merged unit, or clear its idle build
    output."""
    if host._someone_inside(path):
        return
    if host._remove_merged_unit(t, team, path, rp, lane, branch, locked, units, cutoff, dry_run):
        return
    # A zone's build output goes only under its ZIT lock, so it is never cleared under a running ZIT.
    with host._zone_zit_free(t, zone) if zone else host.contextlib.nullcontext(True) as free:
        if free:
            label = f"zone {zone}" if zone else lane or ("work order" if work_order else "request")
            _clear_idle_builds(path, label, dry_run)


def _clear_idle_builds(path: Path, label: str, dry_run: bool) -> None:
    """Clear the worktree's build output once it has been idle for REQUEST_BUILD_IDLE_HOURS."""
    if host._last_activity(path) < host.time.time() - host.REQUEST_BUILD_IDLE_HOURS * 3600:
        for d in host._build_dirs(path):
            host.say_line(f"{label}: {'would clear' if dry_run else 'cleared'} {d.relative_to(path)} in {path.name}")
            if not dry_run:
                host.shutil.rmtree(d, ignore_errors=True)
