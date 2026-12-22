import os
from functools import partial

from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.runner_arguments import runner_arguments


def _judge_config(ctx, line, cwd, envs, after=None):
    readable = judged_part(line.replace("\n", " ; "), "")
    if readable is None:
        return
    commands, inside = argument_commands(readable, after=after)
    for _, own, command in commands + inside:
        inherited = envs | own
        for key in (" split", " shell"):
            if own.get(key):
                _judge_config(ctx, own[key], cwd, inherited)
        if command and os.path.basename(command[0]) == "git":
            check_git(ctx, command[1:], cwd, inherited, config_only=True)


def check_runner_config(ctx, cmd: str, words: list[str], cwd: str | None, envs: dict, *, awk: bool) -> None:
    if awk:
        awk_program(ctx, words, cwd, config_judge=partial(_judge_config, envs=envs))
        return
    for word, after in runner_arguments(cmd, words):
        _judge_config(ctx, word, cwd, envs, after)
