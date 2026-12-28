from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.apply_alias import apply_alias
from dan.hooks.zone_guard.check_staff_diff import check_staff_diff
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.refuse_designer_include import refuse_designer_include
from dan.hooks.zone_guard.refuse_include_gate import refuse_include_gate
from dan.hooks.zone_guard.refuse_sourced_tilde import refuse_sourced_tilde
from dan.hooks.zone_guard.refuse_ssh_command import refuse_ssh_command
from dan.hooks.zone_guard.refuse_staff_include import refuse_staff_include
from dan.hooks.zone_guard.session_value import session_value
from dan.hooks.zone_guard.orc_git_refusal import orc_git_refusal
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.git_c_folder import git_c_folder
from dan.hooks.zone_guard.git_write_paths import git_write_paths
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.judge_alias_bodies import judge_alias_bodies
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.patch_readings import patch_readings
from dan.hooks.zone_guard.r1_others import r1_others
from dan.hooks.zone_guard.refuse_config_write import refuse_config_write
from dan.hooks.zone_guard.refuse_lane_git_paths import refuse_lane_git_paths
from dan.hooks.zone_guard.refuse_program_keys import refuse_program_keys
from dan.hooks.zone_guard.refuse_scratch_commit import refuse_scratch_commit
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
            gcwd, literal = git_c_folder(ctx, args[i + 1], gcwd, literal, envs); i += 2; continue
        if a in ("--git-dir", "--work-tree") and i + 1 < len(args):
            others.append(args[i + 1]); i += 2; continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            others.append(a.split("=", 1)[1]); i += 1; continue
        if a in ("-c", "--namespace", "--exec-path", "--config-env", "--attr-source"):
            i += 2; continue
        i += 1
    return list(dict.fromkeys([gcwd, *literal])), i, c_values, others


def _expanded(ctx, args):
    return [session_value(ctx, word, ctx.state.TOP_LEVEL_COMMAND) or word for word in args]


def _staff_git(ctx, args, cwd, envs, workshop_only, stdin, process):
    expanded = _expanded(ctx, args)
    i = git_options(["git", *expanded])[1] - 1
    refuse_staff_include(ctx, expanded, i, envs)
    if stdin is None:
        refuse_designer_include(ctx, expanded, i, envs)

    def _aliases():
        placed = [home if j < i and expanded[j - 1] == "-C" else word
                  for j, (word, home) in enumerate(zip(expanded, next(patch_readings(ctx, expanded))))]
        for folder in _options(ctx, expanded, cwd, envs)[0]:
            yield apply_alias(ctx, placed, i, envs, folder, reads_stdin=stdin is not None)

    if designer_seat(ctx):
        list(_aliases())
        return False
    direct = workshop_only or stdin is not None or expanded[i:i + 1] in (["apply"], ["am"])
    if not direct and all(alias is None for alias in _aliases()):
        return False
    check_staff_diff(ctx, "git", expanded, cwd, stdin, process, envs)
    return not direct


def check_git(ctx, args: list[str], cwd: str | None, envs=None, *, workshop_only: bool = False,
              config_only: bool = False, stdin: object = None, process: bool = False) -> None:
    refuse_sourced_tilde(ctx, args)
    envs = envs or {}
    options = _options(ctx, args, cwd, envs)
    packages_only = workshop_only or (config_only and not ctx.ORC_ZONE)
    bodies = [(folder, refuse_ssh_command(ctx, args, folder, envs, packages_only=packages_only))
              for folder in options[0]]
    _check_git(ctx, args, cwd, envs, options, workshop_only, config_only, stdin, process)
    if ctx.ORC_ZONE or (packages_only and lane_session(ctx)):
        refuse_include_gate(ctx, args, cwd, envs, options)
    for folder, found in bodies:
        judge_alias_bodies(ctx, found, folder, packages_only)
    expanded = _expanded(ctx, args)
    for folder in _options(ctx, expanded, cwd, envs)[0]:
        refuse_program_keys(ctx, args, expanded, folder or cwd or ctx.SWT, envs)


def _check_git(ctx, args, cwd, envs, options, workshop_only, config_only, stdin, process):
    folders, i, c_values, others = options
    if (config_only or workshop_only) and _staff_git(ctx, args, cwd, envs, workshop_only, stdin, process):
        return
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1:]
    if config_only or workshop_only or ctx.ORC_ZONE:
        refuse_config_write(sub, rest, envs)
        if not config_only:
            _workshop_paths(ctx, sub, rest, folders)
        if ctx.ORC_ZONE and not workshop_only:
            _orc_git(ctx, sub, rest, folders, others)
        return
    _lane_git(ctx, args, i, cwd, folders, c_values, others, envs)


def _orc_git(ctx, sub, rest, folders, others):
    for folder in folders:
        base = folder or ctx.SWT
        where = [base] + [resolve(ctx, o, base) for o in others if "$" not in o]
        why = orc_git_refusal(ctx, sub, rest, folder, where, ctx.manifest, str(ctx.CT_HOME))
        if why:
            deny(why)


def _lane_git(ctx, args, i, cwd, folders, c_values, others, envs):
    sub, rest, gcwd = args[i], args[i + 1:], folders[0]
    if lane_session(ctx):
        argv_aliases, _ = option_aliases(args[:i], envs, argv_only=True)
        followed = cwd or any(value.startswith("/") for value in c_values)
        zone_ref_move(ctx, args, gcwd or ctx.SWT, argv_aliases, envs, gcwd if followed else None)
    refuse_config_write(sub, rest, envs)
    if not orc_only(ctx):
        r1 = r1_others(others, envs)
        runs_in, acts_on, blind = scratch_folders(ctx, cwd, c_values, r1, ctx.SWT)
        aliases, _ = option_aliases(args[:i], envs)
        if _scratch(ctx, args, i, runs_in, acts_on, blind, c_values + r1, aliases, envs):
            return
    _workshop_paths(ctx, sub, rest, folders)
    for folder in folders:
        refuse_lane_git_paths(ctx, sub, rest, folder)


def _scratch(ctx, args, i, runs_in, folders, blind, paths, aliases, envs):
    scratch = any(in_lane_scratch(ctx, w) for w in folders)
    if blind or scratch:
        readable = not any(shell_rewrites(w) for w in paths)
        fork = None
        if readable and not blind and args[i] in ("commit", "push"):
            fork = upstream_prs_lane(ctx, args, runs_in, folders, envs)
        refuse_scratch_commit(ctx, args, i, runs_in, aliases, envs, readable, fork)
    return scratch


def _workshop_paths(ctx, sub, rest, folders):
    for gcwd in folders:
        for _, p, destructive in git_write_paths(ctx, sub, rest, gcwd, workshop=True):
            why = staff_refusal(ctx, p, destructive)
            if why:
                deny(f"{PKG_ROUTE}git {sub} on {why}")
