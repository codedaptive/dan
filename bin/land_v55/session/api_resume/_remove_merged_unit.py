from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _remove_merged_unit(t: Team, team, path: Path, rp: str, lane, branch: str, locked: bool, units: bool, cutoff: float, dry_run: bool) -> bool:
    """Remove a unit worktree that is merged into its lane's standing worktree, clean and idle since cutoff, with its
    branch, or say it would on a dry run. True when it removed the unit or reported a dry-run removal, so the caller
    moves on to the next worktree; False when the tree is not such a unit and the caller goes on to clear its build
    output."""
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
                return True
            for d in host._build_dirs(path):
                host.shutil.rmtree(d, ignore_errors=True)
            r = host.subprocess.run(["git", "-C", str(t.repo), "worktree", "remove", "--force", rp],
                               capture_output=True, text=True)
            if r.returncode == 0:
                host.subprocess.run(["git", "-C", str(t.repo), "branch", "-D", branch], capture_output=True)
                host.say_line(f"{lane}: removed merged unit worktree {path.name}")
            return True
    return False
