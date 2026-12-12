import os

from zone_guard.active import active
from zone_guard.cd_move import cd_move
from zone_guard.check_ccwuji_landing import check_ccwuji_landing
from zone_guard.check_disk_space import check_disk_space
from zone_guard.check_package_manager import check_package_manager
from zone_guard.check_test_route import check_test_route
from zone_guard.check_tool import check_tool
from zone_guard.check_workshop_command import check_workshop_command
from zone_guard.config import LANE, PACKAGE_MANAGERS
from zone_guard.tests_via_jin_refusal import tests_via_jin_refusal


def check_program(words: list[str], cwd: str | None, packages_only: bool, prefix: list[str],
                  envs: dict, shell_vars: dict, passed: dict, stdin: object, process: bool,
                  tool_env: dict) -> str | None:
    cmd = os.path.basename(words[0])
    check_disk_space(cmd)
    args = words[1:]
    if cmd in ("cd", "pushd"):
        return cd_move(args, prefix, cwd)
    if cmd == "ccwuji":
        check_ccwuji_landing(args)
    if LANE:
        tests_via_jin_refusal(words, cwd, shell_vars, packages_only)
    if active() and not packages_only:
        check_test_route(words)
    if cmd in PACKAGE_MANAGERS:
        check_package_manager(words, cwd, envs)
    elif cmd == "eval":
        from zone_guard.check_command import check_command

        check_command(" ".join(args), cwd, packages_only, shell_vars, stdin, process, passed)
    elif packages_only:
        check_workshop_command(cmd, args, cwd, stdin, process)
    else:
        check_tool(cmd, words, cwd, tool_env, stdin, process)
    return cwd
