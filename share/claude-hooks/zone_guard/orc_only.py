from zone_guard.config import ZONE
from zone_guard.lane_rule import lane_rule
from zone_guard.lane_session import lane_session


def orc_only():
    """An unwalled whole-repo lane session (zone ".", with its own worktree) on a team whose
    manifest sets orchestrator_owns; not the orchestrator's own session, which is ORC_ZONE:
    it is refused writes to those paths (R-3, S-8): edits, shell writes and git add, rm and mv,
    and, like every session, a package manager whose project root is outside its walls
    (check_package_manager). git restore, checkout, commit, push and other git subcommands are
    not checked, and no zone fence, test route, make or build check applies to it."""
    return ZONE == "." and lane_session() and not lane_rule().walled() and bool(lane_rule().orchestrator_owns)
