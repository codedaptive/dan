import os

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.cd_move import cd_move
from dan.hooks.zone_guard.check_ccwuji_landing import check_ccwuji_landing
from dan.hooks.zone_guard.check_disk_space import check_disk_space
from dan.hooks.zone_guard.check_memory_reads import check_memory_reads
from dan.hooks.zone_guard.check_package_manager import check_package_manager
from dan.hooks.zone_guard.check_test_route import check_test_route
from dan.hooks.zone_guard.env_writes import env_writes
from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.check_tool import check_tool
from dan.hooks.zone_guard.check_workshop_command import check_workshop_command
from dan.hooks.zone_guard.read_only_agent import read_only_agent_refusal
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.words.config import PACKAGE_MANAGERS, PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.tests_via_jin_refusal import tests_via_jin_refusal


def check_program(ctx, words: list[str], cwd: str | None, packages_only: bool, prefix: list[str],
                  envs: dict, shell_vars: dict, passed: dict, stdin: object, process: bool,
                  tool_env: dict, line_env: dict | None = None, own: dict | None = None) -> str | None:
    cmd = os.path.basename(words[0])
    check_disk_space(cmd)
    args = words[1:]
    if why := read_only_agent_refusal(ctx, words[0], args, tool_env, guessed=shell_rewrites(words[0])):
        deny(PKG_ROUTE + why)
    if cmd in ("cd", "pushd"):
        return cd_move(ctx, args, prefix, cwd)
    check_memory_reads(ctx, args, cwd)
    if cmd == "ccwuji":
        check_ccwuji_landing(ctx, args)
    if ctx.LANE:
        tests_via_jin_refusal(ctx, words, cwd, shell_vars, packages_only)
    if (active(ctx) and not packages_only) or (ctx.LANE and jin_team(ctx)):
        check_test_route(ctx, words, cwd)
    if not packages_only and cmd != "eval":
        env_writes(ctx, words, cwd, line_env, own)
    if cmd in PACKAGE_MANAGERS:
        check_package_manager(ctx, words, cwd, envs)
    elif cmd == "eval":
        check_command = ctx.check_command

        check_command(ctx, " ".join(args), cwd, packages_only, shell_vars, stdin, process, passed)
    elif packages_only:
        check_workshop_command(ctx, cmd, args, cwd, stdin, process)
    else:
        check_tool(ctx, cmd, words, cwd, tool_env, stdin, process)
    return cwd
