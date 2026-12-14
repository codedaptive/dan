import os

from dan.paths.walls import refused_by                                # the ownership rule, shared with push-up
from dan.hooks.zone_guard.zone_guard_own_name import own_name                         # classify's own names at a worktree's top
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.protected import protected
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.worktree_root import worktree_root


def _untracked_root_file(ctx, p):
    """A file of the lane's own at a worktree's top (status.md, notes) that git does not track,
    even with case ignored: on APFS `PACKAGES/x` is the tracked `packages/x`, so a case variant
    of a tracked top entry is never the lane's own (K-31; R-3: case is never folded to let a
    path through). `:(icase,literal)` matches case-blind and takes the name as is (no glob)."""
    wt = worktree_root(ctx, p)
    if wt is None or not ctx.ports.files.exists(wt / '.git'):
        return False
    top = os.path.relpath(p, wt).split(os.sep)[0]
    from dan.model.errors import GitError
    try:
        return not ctx.ports.git.tracks_top(str(wt), top)
    except GitError:
        return False


def classify(ctx, p):
    """'free' (not a folder we guard), 'own' (the lane's ledger, scratchpad, test records (the zone
    tool's and preflight-lookup's plan record, at the worktree's top), `.claude/`,
    or an untracked file at a worktree's top), 'zone', or 'outside'."""
    if not protected(ctx, p):
        return "free"
    if not lane_copy(ctx, p):
        return "outside"
    # The lane's scratchpad and ledger are its own whatever they hold: a git clone
    # kept there (a benchmark checkout, a replayed repo) has a .git that
    # worktree_root would take for a lane worktree and class outside. Commits and
    # pushes from such a clone are refused in check_git (ruling R-1).
    if in_lane_scratch(ctx, p):
        return "own"
    if "/.claude/" in p or p.endswith("/.claude"):
        return "own"
    rel = repo_rel(ctx, p)
    if rel is None:
        return "own"
    if refused_by(rel, lane_rule(ctx)) is None:
        return "zone"
    if own_name(rel):
        return "own"
    if _untracked_root_file(ctx, p):
        return "own"
    return "outside"
