from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.lane_session import lane_session


def orc_only(ctx):
    """An unwalled whole-repo lane session (zone ".", with its own worktree) on a team whose
    manifest sets orchestrator_owns; not the orchestrator's own session, which is ORC_ZONE:
    it is refused writes to those paths (R-3, S-8): edits, shell writes and git add, rm and mv,
    and, like every session, a package manager that is a global install, whose project root
    (also from --dir, -C, --prefix or --cwd, and the one an npm_config_prefix finds) is outside its walls, is not
    found or cannot be known, that has a workspace file above that root outside its walls,
    that names a --workspace, -w, --filter or -F folder outside them, that is `corepack enable`
    without an --install-directory inside them, or whose npm_config_global or
    npm_config_location=global makes it global (check_package_manager). On this lane git add and rm refuse a
    --pathspec-from-file list because the guard cannot read it. When all pathspecs are excludes, the guard
    checks the whole repository from its top, minus the excludes it can read for git add only.
    A git command that moves a zone ref is refused (zone_ref_move); git restore, checkout, commit,
    push and other git subcommands are not checked otherwise, and no zone fence, test route, make or build check applies to it."""
    return ctx.ZONE == "." and lane_session(ctx) and not lane_rule(ctx).walled() and bool(lane_rule(ctx).orchestrator_owns)
