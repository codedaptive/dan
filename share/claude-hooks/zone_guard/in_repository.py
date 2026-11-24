import os
import subprocess
from pathlib import Path

from zone_guard.config import HOME, SWT, TEAM_ROOT
from zone_guard.lane_copy import lane_copy
from zone_guard.worktree_root import worktree_root


def _common_dir(folder):
    """folder's git common dir, absolute and resolved; None on a git error."""
    # Only this folder's own git, never a parent's; the caller's GIT_* would point git elsewhere.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(Path(folder).parent)
    r = subprocess.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, env=env)
    return os.path.realpath(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def in_repository(p):
    """Whether the resolved path p is inside any worktree of this repository: production's checkout
    HOME/devlop/codeteam (live for every team, whatever its git), one of this lane's copies, or a worktree
    (worktree_root) under the team root (a folder with a .git entry, or by position this lane's own
    wo/<lane>/<name>, zwt/<lane> or requests/<name> tree, or any .claude/worktrees/<name> tree) or sharing the lane worktree's git
    common dir. A folder outside the team that is its own git repository (a vendored tool's checkout) is not in it
    (Orc #14213). Production is matched case-folded: on a case-insensitive disk HOME/devlop/CODETEAM is the same
    checkout (Orc #14673)."""
    production = os.path.realpath(HOME / "devlop" / "codeteam").casefold()
    folded = str(p).casefold()
    if folded == production or folded.startswith(production + "/"):
        return True
    if lane_copy(p):
        return True
    wt = worktree_root(p)
    if wt is None:
        return False
    if TEAM_ROOT and str(wt).startswith(str(TEAM_ROOT) + "/"):
        return True
    if not SWT:
        return False
    mine = _common_dir(wt)
    return mine is not None and mine == _common_dir(SWT)
