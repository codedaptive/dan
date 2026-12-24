import os

from dan.hooks.words.config import CCWUJI_ROUTE, CREW_ROUTE, GIT_ROUTE, OWNER_ROUTE, PKG_ROUTE, TEST_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_runner_config import check_runner_config
from dan.hooks.zone_guard.judge_arguments import judge_arguments
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.placeholder_program import placeholder_program
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.runner_positions import runner_positions
from dan.hooks.zone_guard.ssh_file_fed import ssh_file_fed
from dan.hooks.zone_guard.ssh_local_command import ssh_local_command
from dan.hooks.zone_guard.stdin_shell_argument import stdin_shell_argument
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL
from dan.model.errors import Denied

_MESSAGE_TAKERS = frozenset(("codeteam-land", "ccwuji"))
_AWKS = frozenset(("awk", "gawk", "mawk", "nawk"))
ROUTES = (TEST_ROUTE, OWNER_ROUTE, CREW_ROUTE, GIT_ROUTE, CCWUJI_ROUTE, PKG_ROUTE)


def inner_git(ctx, cmd: str, words: list[str], cwd: str | None, envs: dict, *, workshop_only: bool = False,
              stdin: object = None) -> None:
    """Judge the git commands an unlisted runner can run. On a lane, judge_arguments judges each argument's
    program word and the lines it runs. With stdin, check_git_apply also judges a runner's git aliases and
    patch targets. An awk program goes to awk_program instead.

    With stdin fed, both paths check runner arguments for shells that read commands from stdin, except when
    ssh feeds a remote command a file. For rewritten words, only positions marked by runner_positions inherit
    stdin, including the remote command after a target; a lone one in a runner's program slot is a shell. Fed ssh
    is refused if its options or home config can run a local command or include other config.
    On the config-only path, check_runner_config also checks the program itself for rewritten stdin, judges
    literal and rewritten git commands (config writes, includes, aliases and stdin-fed patches), and refuses
    unreadable awk commands, but skips awk file redirects, code loads and indirect calls."""
    if ctx.state.REFEED and words[0] == INPUT:
        placeholder_program(ctx, words[1:], INPUT)
    if cmd == "git" or cmd in NOT_RUNNERS or cmd in _MESSAGE_TAKERS:
        return
    if workshop_only or ctx.ORC_ZONE or not lane_session(ctx):
        check_runner_config(ctx, cmd, words, cwd, envs, awk=cmd in _AWKS, stdin=stdin)
        return
    if cmd in _AWKS:
        awk_program(ctx, words, cwd)
        return
    arguments = runner_arguments(cmd, words)
    if stdin is not None:
        _check_stdin(ctx, cmd, words, stdin, arguments)
        _stdin_git(ctx, arguments, cwd, envs, stdin)
    judge_arguments(ctx, arguments, cwd, envs)


def _check_stdin(ctx, cmd, words, stdin, arguments):
    if ssh_local_command(ctx, cmd, words):
        deny(STDIN_SHELL_REFUSAL)
    if ssh_file_fed(ctx, cmd, stdin):
        return
    for word, after, program, lone in runner_positions(cmd, arguments):
        if stdin_shell_argument(word, after, fed=program, lone=lone):
            deny(STDIN_SHELL_REFUSAL)


def _stdin_git(ctx, arguments, cwd, envs, stdin):
    for word, after in arguments:
        commands, inside = argument_commands(word)
        for _, own, command in commands + inside:
            if not command:
                continue
            args = command[1:] or after
            if os.path.basename(command[0]) != "git" and not rewritten_program(command[0], args):
                continue
            try:
                check_git_apply(ctx, args, cwd, stdin=stdin, envs=envs | own)
            except Denied as error:
                if str(error).startswith(ROUTES):
                    raise
                raise Denied(f"{GIT_ROUTE}{error}", error.ask) from None
