import os
import subprocess

import zone_guard.config  # noqa: F401  (before lane_walls: it puts share/ on sys.path)
from lane_walls import refused_by                                # the ownership rule, shared with push-up
from zone_guard_own_name import own_name                         # classify's own names at a worktree's top
from zone_guard.in_lane_scratch import in_lane_scratch
from zone_guard.lane_copy import lane_copy
from zone_guard.lane_rule import lane_rule
from zone_guard.protected import protected
from zone_guard.repo_rel import repo_rel
from zone_guard.worktree_root import worktree_root


def _untracked_root_file(p):
    """A file of the lane's own at a worktree's top (status.md, notes) that git does not track,
    even with case ignored: on APFS `PACKAGES/x` is the tracked `packages/x`, so a case variant
    of a tracked top entry is never the lane's own (K-31; R-3: case is never folded to let a
    path through). `:(icase,literal)` matches case-blind and takes the name as is (no glob)."""
    wt = worktree_root(p)
    if wt is None or not (wt / ".git").exists():
        return False
    top = os.path.relpath(p, wt).split(os.sep)[0]
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(wt.parent))   # this worktree's git, never a parent's
    # Any of these in the caller's environment would turn off or change the pathspec magic
    # (GIT_LITERAL_PATHSPECS=1 makes `:(icase,literal)PACKAGES` match nothing: untracked, allowed).
    for k in ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"):
        env.pop(k, None)
    r = subprocess.run(["git", "-C", str(wt), "ls-files", "--", f":(icase,literal){top}"],
                       capture_output=True, text=True, env=env)
    return r.returncode == 0 and not r.stdout.strip()


def classify(p):
    """'free' (not a folder we guard), 'own' (the lane's ledger, scratchpad, test records (the zone
    tool's and preflight-lookup's plan record, at the worktree's top), `.claude/`,
    or an untracked file at a worktree's top), 'zone', or 'outside'."""
    if not protected(p):
        return "free"
    if not lane_copy(p):
        return "outside"
    # The lane's scratchpad and ledger are its own whatever they hold: a git clone
    # kept there (a benchmark checkout, a replayed repo) has a .git that
    # worktree_root would take for a lane worktree and class outside. Commits and
    # pushes from such a clone are refused in check_git (ruling R-1).
    if in_lane_scratch(p):
        return "own"
    if "/.claude/" in p or p.endswith("/.claude"):
        return "own"
    rel = repo_rel(p)
    if rel is None:
        return "own"
    if refused_by(rel, lane_rule()) is None:
        return "zone"
    if own_name(rel):
        return "own"
    if _untracked_root_file(p):
        return "own"
    return "outside"
