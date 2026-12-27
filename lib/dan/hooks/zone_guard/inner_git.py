import os

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_runner_config import check_runner_config
from dan.hooks.zone_guard.git_routed import git_routed
from dan.hooks.zone_guard.judge_arguments import judge_arguments
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.placeholder_program import placeholder_program
from dan.hooks.zone_guard.refuse_ssh_local import refuse_ssh_local
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.runner_positions import runner_positions
from dan.hooks.zone_guard.say_body import say_body
from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.hooks.zone_guard.sed_scripts import sed_scripts
from dan.hooks.zone_guard.ssh_file_fed import ssh_file_fed
from dan.hooks.zone_guard.stdin_shell_argument import stdin_shell_argument
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL
from dan.hooks.zone_guard.writer_options import writer_options
from dan.model.errors import Denied

_MESSAGE_TAKERS = frozenset(("codeteam-land", "ccwuji"))
_AWKS = frozenset(("awk", "gawk", "mawk", "nawk"))


def inner_git(ctx, cmd: str, words: list[str], cwd: str | None, envs: dict, *, workshop_only: bool = False,
              stdin: object = None) -> None:
    if ctx.state.REFEED and words[0] == INPUT:
        placeholder_program(ctx, words[1:], INPUT)
    if cmd == "git" or cmd in NOT_RUNNERS or cmd in _MESSAGE_TAKERS:
        return
    words = words[:len(words) - len(say_body(ctx, cmd, words))]
    if workshop_only or ctx.ORC_ZONE or not lane_session(ctx):
        check_runner_config(ctx, cmd, words, cwd, envs, awk=cmd in _AWKS, stdin=stdin)
        return
    if cmd in _AWKS:
        awk_program(ctx, words, cwd)
        return
    refuse_ssh_local(ctx, cmd, words, stdin)
    arguments = runner_arguments(cmd, _sed_words(cmd, words) if cmd in ("sed", "gsed") else words)
    if stdin is not None:
        _check_stdin(ctx, cmd, words, stdin, arguments)
        _stdin_git(ctx, arguments, cwd, envs, stdin)
    judge_arguments(ctx, cmd, arguments, cwd, envs)


def _sed_words(cmd, words):
    positions = []
    options = list(writer_options(cmd, words[1:], positions=positions))
    scripts, _ = sed_scripts(options)
    result = words[:]
    for index in reversed(scripts):
        kind, value = options[index]
        if kind != "f" and (parsed := sed_script_targets(value)) is not None:
            start = positions[index] + 1
            result[start:start + 1] = parsed[2]
    return result


def _check_stdin(ctx, cmd, words, stdin, arguments):
    if ssh_file_fed(ctx, cmd, stdin):
        return
    for word, after, program, lone in runner_positions(cmd, arguments, ctx.state.QUOTED_WORDS):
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
            previous, ctx.state.TILDE_QUOTES = ctx.state.TILDE_QUOTES, {}
            try:
                check_git_apply(ctx, args, cwd, stdin=stdin, envs=envs | own)
            except Denied as error:
                raise git_routed(error) from None
            finally:
                ctx.state.TILDE_QUOTES = previous
