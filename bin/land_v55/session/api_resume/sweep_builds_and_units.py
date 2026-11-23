from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_builds_and_units(t: Team, team, dry_run: bool, builds_only: bool = False):
    """Remove unit worktrees idle for BUILD_IDLE_HOURS whose branch is in their lane's standing worktree (not on a
    v5.5 team), and build output in request, unit, v5.4 work order and v5.5 zone trees idle for
    REQUEST_BUILD_IDLE_HOURS; a zone tree's goes only while its ZIT lock is free, and the sweep holds that lock as it
    clears. Standing worktrees, snapshots and worktrees a process is working in are left as they are."""
    standing = {str(host.lane_wt(t, n, r).resolve()): n for n, r in team["lanes"].items()}
    lane_dirs = {str(t.lane_dir(n).resolve()): n for n in team["lanes"]}
    # codeteam-land's work order trees, <worktree_root>/wo/<zone>/<wo>: v5.4's request worktrees. Only their build
    # output goes (moot #3885, 2026-11-11: 66 trees held 189 GB and the disk filled; the sweep had skipped them).
    wo_root = str((t.root / "wo").resolve()) + "/"
    # v5.5's zone folders, <worktree_root>/zwt/<zone>, compared resolved (macOS /var is /private/var).
    zwt = (t.root / "zwt").resolve()
    cutoff = host.time.time() - host.BUILD_IDLE_HOURS * 3600
    # On a v5.5 team a zone-folder lane has no standing worktree to cut units from or merge them into; its zone
    # folders are swept for build output only.
    units = not builds_only and not host.land_v55(t)
    for tr in host._worktrees(t.repo):
        path = host.Path(tr.get("worktree", ""))
        if not path.is_dir() or str(path.resolve()) in standing or tr.get("bare"):
            continue
        # A lead's worktree stays locked while the session that spawned it runs,
        # long after the lead returns; it keeps its files, and idle build output goes.
        locked = bool(tr.get("locked"))
        branch = str(tr.get("branch", "")).removeprefix("refs/heads/")
        if branch.startswith(("snap/", "pin/")):
            continue
        resolved = path.resolve()
        rp = str(resolved)
        lane = next((n for d, n in lane_dirs.items() if rp.startswith(d + "/")), None)
        work_order = rp.startswith(wo_root)
        zone = resolved.name if resolved.parent == zwt else None
        if not lane and not work_order and not zone and "/.claude/worktrees/" not in rp:
            continue        # a worktree outside the team's folders belongs to someone else
        try:
            if host._someone_inside(path):
                continue
            # A unit worktree in a lane folder whose branch is in the lane's standing worktree. With that worktree
            # absent there is nothing to merge into, and the unit is swept like any other tree, for build output only.
            swt = host.lane_wt(t, lane, team["lanes"][lane]) if lane else None
            if units and swt and swt.is_dir() and branch and not locked and "/.claude/worktrees/" not in rp and not host._unit_open(team, branch):
                ancestry = host.subprocess.run(["git", "-C", str(swt), "merge-base", "--is-ancestor", branch, "HEAD"],
                                               capture_output=True, text=True)
                # 0 is an ancestor and 1 is not; any other code is git failing, as in a lane folder that is not a worktree.
                if ancestry.returncode not in (0, 1):
                    host.say_line(f"{lane}: {ancestry.stderr.strip()}")
                merged = ancestry.returncode == 0
                clean = not host.subprocess.run(["git", "-C", rp, "status", "--porcelain", "--untracked-files=no"],
                                           capture_output=True, text=True).stdout.strip()
                if merged and clean and host._last_activity(path) < cutoff:
                    if dry_run:
                        host.say_line(f"{lane}: would remove merged unit worktree {path.name}")
                        continue
                    for d in host._build_dirs(path):
                        host.shutil.rmtree(d, ignore_errors=True)
                    r = host.subprocess.run(["git", "-C", str(t.repo), "worktree", "remove", "--force", rp],
                                       capture_output=True, text=True)
                    if r.returncode == 0:
                        host.subprocess.run(["git", "-C", str(t.repo), "branch", "-D", branch], capture_output=True)
                        host.say_line(f"{lane}: removed merged unit worktree {path.name}")
                    continue
            # A zone's build output goes only under its ZIT lock, so it is never cleared under a running ZIT.
            with host._zone_zit_free(t, zone) if zone else host.contextlib.nullcontext(True) as free:
                if free:
                    label = f"zone {zone}" if zone else lane or ("work order" if work_order else "request")
                    _clear_idle_builds(path, label, dry_run)
        except (OSError, ValueError):
            continue


def _clear_idle_builds(path: Path, label: str, dry_run: bool) -> None:
    """Clear the worktree's build output once it has been idle for REQUEST_BUILD_IDLE_HOURS."""
    if host._last_activity(path) < host.time.time() - host.REQUEST_BUILD_IDLE_HOURS * 3600:
        for d in host._build_dirs(path):
            host.say_line(f"{label}: {'would clear' if dry_run else 'cleared'} {d.relative_to(path)} in {path.name}")
            if not dry_run:
                host.shutil.rmtree(d, ignore_errors=True)
