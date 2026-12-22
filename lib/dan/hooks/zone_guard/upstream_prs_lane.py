from dan.hooks.session import Session
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.clone_dirs import clone_dirs
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.lone_line import lone_line
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.hooks.zone_guard.program_keys import program_keys
from dan.model.errors import ProcessError


def _lane_fork(ctx):
    lanes = cached_manifest(ctx).get("lanes")
    if not isinstance(lanes, list) or not all(isinstance(row, dict) for row in lanes):
        return None
    matches = [row for row in lanes if row.get("name") == ctx.LANE]
    if len(matches) != 1:
        return None
    fork = matches[0].get("upstream_prs")
    if not isinstance(fork, dict):
        return None
    for key in ("remote", "url"):
        if not isinstance(fork.get(key), str) or not fork[key]:
            return None
    return fork


def upstream_prs_lane(ctx: Session, args: list[str], runs_in: list[str], folders: list[str],
                      envs: dict[str, str]) -> dict | None:
    fork = _lane_fork(ctx)
    if not fork or ctx.state._depth != 1 or not lone_line(ctx.state.TOP_LEVEL_COMMAND):
        return None
    try:
        if not all(in_lane_scratch(ctx, folder, ("scratchpad",)) for folder in folders):
            return None
        options, _ = git_options(["git", *args])
        for folder in runs_in:
            if program_keys(ctx, folder, args, options, envs):
                return None
            if clone_dirs(ctx, folder, args, options, envs) is None:
                return None
    except (OSError, ValueError, ProcessError):
        return None
    return fork
