from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.apply_alias import apply_alias
from dan.hooks.zone_guard.check_staff_diff import check_staff_diff
from dan.hooks.zone_guard.refuse_ssh_command import refuse_ssh_command
from dan.hooks.zone_guard.refuse_staff_include import refuse_staff_include
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.orc_git_refusal import orc_git_refusal
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.crew_zone_folder import crew_zone_folder
from dan.hooks.zone_guard.crew_zone_refusal import crew_zone_refusal
from dan.hooks.zone_guard.git_c_folder import git_c_folder
from dan.hooks.zone_guard.git_write_paths import git_write_paths
from dan.hooks.zone_guard.holds_zone import holds_zone
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.lane_refusal import lane_refusal
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.r1_others import r1_others
from dan.hooks.zone_guard.refuse_config_write import refuse_config_write
from dan.hooks.zone_guard.refuse_program_keys import refuse_program_keys
from dan.hooks.zone_guard.refuse_scratch_commit import refuse_scratch_commit
from dan.hooks.zone_guard.refuses_write import refuses_write
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.scratch_folders import scratch_folders
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.upstream_prs_lane import upstream_prs_lane
from dan.hooks.zone_guard.zone_ref_move import zone_ref_move


def _options(ctx, args, cwd, envs):
    gcwd, i, c_values, literal = cwd, 0, [], []
    others = [v for k, v in (envs or {}).items() if k in ("GIT_DIR", "GIT_WORK_TREE")]
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            c_values.append(args[i + 1])
            gcwd, literal = git_c_folder(ctx, args[i + 1], gcwd, literal); i += 2; continue
        if a in ("--git-dir", "--work-tree") and i + 1 < len(args):
            others.append(args[i + 1]); i += 2; continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            others.append(a.split("=", 1)[1]); i += 1; continue
        if a in ("-c", "--namespace", "--exec-path", "--config-env", "--attr-source"):
            i += 2; continue
        i += 1
    return gcwd, i, c_values, others, literal


def _expanded(ctx, args):
    return [session_value(ctx, word, ctx.state.TOP_LEVEL_COMMAND) or word for word in args]


def _staff_git(ctx, args, cwd, envs, workshop_only, stdin, process):
    expanded = _expanded(ctx, args)
    i = git_options(["git", *expanded])[1] - 1
    refuse_staff_include(ctx, expanded, i, envs)
    if workshop_only or stdin is not None or expanded[i:i + 1] in (["apply"], ["am"]):
        check_staff_diff(ctx, "git", expanded, cwd, stdin, process, envs)
        return False
    if apply_alias(ctx, expanded, i, envs, _options(ctx, expanded, cwd, envs)[0], reads_stdin=False) is None:
        return False
    check_staff_diff(ctx, "git", expanded, cwd, stdin, process, envs)
    return True


def check_git(ctx, args: list[str], cwd: str | None, envs=None, *, workshop_only: bool = False,
              config_only: bool = False, stdin: object = None, process: bool = False) -> None:
    envs = envs or {}
    _check_git(ctx, args, cwd, envs, workshop_only, config_only, stdin, process)
    expanded = _expanded(ctx, args)
    refuse_program_keys(ctx, args, expanded, _options(ctx, expanded, cwd, envs)[0] or cwd or ctx.SWT, envs)


def _check_git(ctx, args, cwd, envs, workshop_only, config_only, stdin, process):
    gcwd, i, c_values, others, literal = _options(ctx, args, cwd, envs)
    refuse_ssh_command(ctx, args[:git_options(["git", *args])[1] - 1], gcwd, envs,
                       packages_only=workshop_only or (config_only and not ctx.ORC_ZONE))
    if (config_only or workshop_only) and _staff_git(ctx, args, cwd, envs, workshop_only, stdin, process):
        return
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1:]
    if config_only or workshop_only or ctx.ORC_ZONE:
        refuse_config_write(sub, rest, envs)
        if not config_only:
            _workshop_paths(ctx, sub, rest, [gcwd, *literal])
        if workshop_only or not ctx.ORC_ZONE:
            return
        where = [gcwd or ctx.SWT] + [resolve(ctx, o, gcwd or ctx.SWT) for o in others if "$" not in o]
        why = orc_git_refusal(ctx, sub, rest, gcwd, where, ctx.manifest, str(ctx.CT_HOME))
        if why:
            deny(why)
        return
    _lane_git(ctx, args, i, cwd, gcwd, c_values, others, envs, literal)


def _lane_git(ctx, args, i, cwd, gcwd, c_values, others, envs, literal):
    sub, rest = args[i], args[i + 1:]
    if lane_session(ctx):
        argv_aliases, _ = option_aliases(args[:i], envs, argv_only=True)
        zone_ref_move(ctx, args, gcwd or ctx.SWT, argv_aliases, envs)
    refuse_config_write(sub, rest, envs)
    if not orc_only(ctx):
        r1 = r1_others(others, envs)
        runs_in, folders, blind = scratch_folders(ctx, cwd, c_values, r1, ctx.SWT)
        aliases, _ = option_aliases(args[:i], envs)
        if _scratch(ctx, args, i, runs_in, folders, blind, c_values + r1, aliases, envs):
            return
    _workshop_paths(ctx, sub, rest, [gcwd, *literal])
    _lane_paths(ctx, sub, rest, gcwd)


def _scratch(ctx, args, i, runs_in, folders, blind, paths, aliases, envs):
    scratch = any(in_lane_scratch(ctx, w) for w in folders)
    if blind or scratch:
        readable = not any(shell_rewrites(w) for w in paths)
        fork = None
        if readable and not blind and args[i] in ("commit", "push"):
            fork = upstream_prs_lane(ctx, args, runs_in, folders, envs)
        refuse_scratch_commit(ctx, args, i, runs_in, aliases, envs, readable, fork)
    return scratch


def _lane_paths(ctx, sub, rest, gcwd):
    if sub not in ("add", "rm", "mv"):
        return
    if gcwd and crew_zone_folder(ctx, ctx.ports.files.realpath(gcwd)):
        deny(crew_zone_refusal(ctx, f"git {sub} in `{gcwd}`", gcwd))
    for a, p, _ in git_write_paths(ctx, sub, rest, gcwd, workshop=False):
        if crew_zone_folder(ctx, p):
            deny(crew_zone_refusal(ctx, f"git {sub} on `{a}`", gcwd))
        if not ctx.isfile(p) and holds_zone(ctx, p):
            continue
        if refuses_write(ctx, p):
            deny(lane_refusal(ctx, f"git {sub} on `{a}`", p))


def _workshop_paths(ctx, sub, rest, folders):
    for gcwd in dict.fromkeys(folders):
        for _, p, destructive in git_write_paths(ctx, sub, rest, gcwd, workshop=True):
            why = staff_refusal(ctx, p, destructive)
            if why:
                deny(f"{PKG_ROUTE}git {sub} on {why}")
