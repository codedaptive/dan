import os
from functools import partial

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.zone_guard.awk_program import awk_program
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.config_commands import config_commands
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.kept_spans import kept_spans
from dan.hooks.zone_guard.refuse_blank_split import refuse_blank_split
from dan.hooks.zone_guard.refuse_environment_program_keys import refuse_environment_program_keys
from dan.hooks.zone_guard.refuse_ssh_local import refuse_ssh_local
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.rewritten_stdin import rewritten_stdin
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.runner_positions import runner_positions
from dan.hooks.zone_guard.runner_text import runner_text
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.ssh_file_fed import ssh_file_fed
from dan.hooks.zone_guard.stdin_shell_argument import stdin_shell_argument
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL
from dan.hooks.zone_guard.unknown_config import unknown_config


def _check_program(ctx, words, cwd, envs, stdin, named=False, *, remote=False):
    git = os.path.basename(words[0]) == "git"
    if not git and declared_pairs(words) is None:
        refuse_environment_program_keys(ctx, os.path.basename(words[0]), envs)
    if words[0] == SHELL_STDIN or (not remote and stdin is not None and rewritten_stdin(words)):
        deny(STDIN_SHELL_REFUSAL)
    rewritten = rewritten_program(words[0], words[1:]) or (named and shell_rewrites(words[0]))
    if not rewritten and not named and shell_rewrites(words[0]):
        deny(f"git config write outside the clone: the command word `{words[0]}` is rewritten by the shell, so the "
             f"guard cannot tell whether it changes git config outside the clone (ruling R-1); name the program")
    if rewritten or git:
        i = git_options(["git", *words[1:]])[1] - 1
        unread = not git and i < len(words) - 1 and shell_rewrites(words[1 + i])
        check_git(ctx, words[1:], cwd, envs, config_only=True, stdin=None if unread else stdin)


def _judge_config(ctx, line, cwd, envs, after=None, remote=False, stdin=None, lone=False, reparsed=False,
                  marked=False):
    """Judges the commands of `line`, a runner's argument (with the words `after` it) or a line nested in one. In an
    argument, a substitution the outer shell runs is judged without the exports `line` makes (kept_spans). A runner
    that runs no line the guard reads has its config pairs judged (refuse_blank_split). When a shell parses `line`
    again (`reparsed`, or an argument of more than one word, a substitution being one), its commands outside the
    substitutions the outer shell runs (runner_text) are judged a second time under unknown_config's mark, unless
    `line` is itself judged under it (`marked`); second, so a refusal that names more than the mark comes first."""
    if not remote and stdin_shell_argument(line, after, fed=stdin is not None, lone=lone):
        deny(STDIN_SHELL_REFUSAL)
    readable = judged_part(line, "")
    if readable is None:
        return
    kept = None if marked or after is None else [own for _, _, own in kept_spans(ctx.state.TOP_LEVEL_COMMAND, readable)]
    commands, named = config_commands(readable, after, kept)
    for words, own, command in commands:
        inherited = envs | own
        if not command and not own.get(" split", "$").strip():
            refuse_blank_split(ctx, words, inherited)
        for key in (" split", " shell"):
            if own.get(key) and not (remote and key == " split" and own[key] == SHELL_STDIN):
                _judge_config(ctx, own[key], cwd, inherited, remote=remote, stdin=stdin,
                              reparsed=" reparsed" in own, marked=marked)
        if command:
            _check_program(ctx, command, cwd, inherited, stdin, named, remote=remote)
    outside, mark = runner_text(ctx.state.TOP_LEVEL_COMMAND, line), unknown_config(line)
    if mark and not marked and (reparsed or (after is not None and len(outside.split()) > 1)):
        _judge_config(ctx, outside, cwd, envs | mark, after, remote, marked=True)


def check_runner_config(ctx, cmd: str, words: list[str], cwd: str | None, envs: dict, *, awk: bool,
                        stdin: object = None) -> None:
    if declared_pairs(words[:1]) is not None:
        return
    _check_program(ctx, words, cwd, envs, stdin)
    refuse_ssh_local(ctx, cmd, words, stdin)
    if awk:
        awk_program(ctx, words, cwd, config_judge=partial(_judge_config, envs=envs, stdin=stdin))
        return
    remote = ssh_file_fed(ctx, cmd, stdin)
    arguments = runner_arguments(cmd, words)
    for word, after, program, lone in runner_positions(cmd, arguments, ctx.state.QUOTED_WORDS):
        _judge_config(ctx, word, cwd, envs, after, remote=remote, stdin=stdin if program else None, lone=lone)
