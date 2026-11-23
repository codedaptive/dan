from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _merged_idle_unit(t: Team, team, path: Path, rp: str, lane, branch: str, locked: bool, units: bool, cutoff: float) -> bool:
    """True when units are swept and the tree is an unlocked, closed unit outside .claude/worktrees on a branch, with its
    lane's standing worktree present (_unit_candidate), that branch is merged into the standing worktree's HEAD, and
    the tree has no tracked changes and has been idle since cutoff."""
    # A unit worktree in a lane folder whose branch is in the lane's standing worktree. With that worktree
    # absent there is nothing to merge into, and the unit is swept like any other tree, for build output only.
    swt = host.lane_wt(t, lane, team["lanes"][lane]) if lane else None
    if not _unit_candidate(team, swt, rp, branch, locked, units):
        return False
    ancestry = host.subprocess.run(["git", "-C", str(swt), "merge-base", "--is-ancestor", branch, "HEAD"],
                                   capture_output=True, text=True)
    # 0 is an ancestor and 1 is not; any other code is git failing, as in a lane folder that is not a worktree.
    if ancestry.returncode not in (0, 1):
        host.say_line(f"{lane}: {ancestry.stderr.strip()}")
    merged = ancestry.returncode == 0
    clean = not host.subprocess.run(["git", "-C", rp, "status", "--porcelain", "--untracked-files=no"],
                                    capture_output=True, text=True).stdout.strip()
    return merged and clean and host._last_activity(path) < cutoff


def _unit_candidate(team, swt: Path | None, rp: str, branch: str, locked: bool, units: bool) -> bool:
    """True when units are swept and the tree is an unlocked, closed unit outside .claude/worktrees on a branch, with
    its lane's standing worktree present to check the branch against."""
    return bool(units and swt and swt.is_dir() and branch and not locked and "/.claude/worktrees/" not in rp
                and not host._unit_open(team, branch))
