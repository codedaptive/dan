import os

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.cargo_publish_refusal import cargo_publish_refusal
from dan.hooks.zone_guard.cd_move import cd_move
from dan.hooks.zone_guard.check_ccwuji_landing import check_ccwuji_landing
from dan.hooks.zone_guard.check_disk_space import check_disk_space
from dan.hooks.zone_guard.check_package_manager import check_package_manager
from dan.hooks.zone_guard.check_runner_config import check_runner_config
from dan.hooks.zone_guard.check_test_route import check_test_route
from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.check_tool import check_tool
from dan.hooks.zone_guard.check_workshop_command import check_workshop_command
from dan.hooks.words.config import PACKAGE_MANAGERS
from dan.hooks.zone_guard.package_exec_command import package_exec_command
from dan.hooks.zone_guard.refuse_config_file_writes import refuse_config_file_writes
from dan.hooks.zone_guard.refuse_environment_program_keys import refuse_environment_program_keys
from dan.hooks.zone_guard.segment_prefix import UNREAD_EXPORT
from dan.hooks.zone_guard.tests_via_jin_refusal import tests_via_jin_refusal


def _check_lane(ctx, words, cwd, packages_only, envs, shell_vars):
    if ctx.LANE:
        cargo_publish_refusal(ctx, words, cwd, shell_vars)
        tests_via_jin_refusal(ctx, words, cwd,
                              shell_vars | {UNREAD_EXPORT: "1"} if UNREAD_EXPORT in envs else shell_vars, packages_only)
    if (active(ctx) and not packages_only) or (ctx.LANE and jin_team(ctx)):
        check_test_route(ctx, words, cwd, shell_vars)


def _check_package_exec(ctx, words, cwd, envs):
    command = package_exec_command(words)
    if command:
        cmd = os.path.basename(command[0])
        check_runner_config(ctx, cmd, command, cwd, envs, awk=cmd in ("awk", "gawk", "mawk", "nawk"))


def check_program(ctx, words: list[str], cwd: str | None, packages_only: bool, prefix: list[str],
                  envs: dict, shell_vars: dict, passed: dict, stdin: object, process: bool,
                  tool_env: dict) -> str | None:
    cmd = os.path.basename(words[0])
    check_disk_space(cmd)
    args = words[1:]
    if cmd in ("cd", "pushd"):
        return cd_move(ctx, args, prefix, cwd)
    if cmd != "git" and declared_pairs(words) is None:
        refuse_environment_program_keys(ctx, cmd, {**envs, **tool_env})
    if cmd == "ccwuji":
        check_ccwuji_landing(ctx, args)
    _check_lane(ctx, words, cwd, packages_only, envs, shell_vars)
    if cmd in PACKAGE_MANAGERS:
        check_package_manager(ctx, words, cwd, envs)
        _check_package_exec(ctx, words, cwd, envs)
    elif cmd == "eval":
        check_command = ctx.check_command

        check_command(ctx, " ".join(args), cwd, packages_only, shell_vars, stdin, process, passed)
    else:
        if packages_only:
            check_workshop_command(ctx, cmd, args, cwd, stdin, process, tool_env)
        else:
            check_tool(ctx, cmd, words, cwd, tool_env, stdin, process)
        refuse_config_file_writes(ctx, cmd, args, cwd)
    return cwd
