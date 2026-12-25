import os
from functools import partial

from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.config_commands import config_commands
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.outside_substitutions import outside_substitutions
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.rewritten_stdin import rewritten_stdin
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.runner_positions import runner_positions
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.ssh_file_fed import ssh_file_fed
from dan.hooks.zone_guard.ssh_local_command import ssh_local_command
from dan.hooks.zone_guard.ssh_local_refusal import SSH_LOCAL_REFUSAL
from dan.hooks.zone_guard.stdin_shell_argument import stdin_shell_argument
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL
from dan.hooks.zone_guard.unknown_config import unknown_config


def _check_program(ctx, words, cwd, envs, stdin, named=False, *, remote=False):
    if words[0] == SHELL_STDIN or (not remote and stdin is not None and rewritten_stdin(words)):
        deny(STDIN_SHELL_REFUSAL)
    rewritten = rewritten_program(words[0], words[1:]) or (named and shell_rewrites(words[0]))
    if not rewritten and not named and shell_rewrites(words[0]):
        deny(f"git config write outside the clone: the command word `{words[0]}` is rewritten by the shell, so the "
             f"guard cannot tell whether it changes git config outside the clone (ruling R-1); name the program")
    git = os.path.basename(words[0]) == "git"
    if rewritten or git:
        i = git_options(["git", *words[1:]])[1] - 1
        unread = not git and i < len(words) - 1 and shell_rewrites(words[1 + i])
        check_git(ctx, words[1:], cwd, envs, config_only=True, stdin=None if unread else stdin)


def _judge_config(ctx, line, cwd, envs, after=None, remote=False, stdin=None, lone=False, reparsed=False):
    """Judges the commands of `line`, a runner's argument (with the words `after` it) or a line nested in one. When a
    shell parses it again (`reparsed`, or an argument of more than one word, a substitution being one), its commands
    outside substitutions are judged a second time under unknown_config's mark; second, so a refusal that names more
    than the mark comes first."""
    if not remote and stdin_shell_argument(line, after, fed=stdin is not None, lone=lone):
        deny(STDIN_SHELL_REFUSAL)
    readable = judged_part(line.replace("\n", " ; "), "")
    if readable is None:
        return
    commands, named = config_commands(readable, after)
    for _, own, command in commands:
        inherited = envs | own
        for key in (" split", " shell"):
            if own.get(key) and not (remote and key == " split" and own[key] == SHELL_STDIN):
                _judge_config(ctx, own[key], cwd, inherited, remote=remote, stdin=stdin,
                              reparsed=" reparsed" in own)
        if command:
            _check_program(ctx, command, cwd, inherited, stdin, named, remote=remote)
    outside, mark = outside_substitutions(line), unknown_config(line)
    if mark and not mark.keys() <= envs.keys() and (reparsed or (after is not None and len(outside.split()) > 1)):
        _judge_config(ctx, outside, cwd, envs | mark, after, remote)


def check_runner_config(ctx, cmd: str, words: list[str], cwd: str | None, envs: dict, *, awk: bool,
                        stdin: object = None) -> None:
    _check_program(ctx, words, cwd, envs, stdin)
    if ssh_local_command(ctx, cmd, words, fed=stdin is not None):
        deny(STDIN_SHELL_REFUSAL if stdin is not None else SSH_LOCAL_REFUSAL)
    if awk:
        awk_program(ctx, words, cwd, config_judge=partial(_judge_config, envs=envs, stdin=stdin))
        return
    remote = ssh_file_fed(ctx, cmd, stdin)
    for word, after, program, lone in runner_positions(cmd, runner_arguments(cmd, words)):
        _judge_config(ctx, word, cwd, envs, after, remote=remote, stdin=stdin if program else None, lone=lone)
