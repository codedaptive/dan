import re

from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.env_writes import env_writes
from dan.hooks.zone_guard.inner_git import inner_git

_PLACEHOLDER = re.compile(r"(?<!\$)\{[^{}]*\}")


def _readable(line):
    try:
        tokens(line)
    except ValueError:
        return False
    return True


def _parallel_writes(ctx, words, line, cwd, envs):
    """Judges (env_writes) the VAR= prefix that starts the line `line` the parallel command `words` runs, each
    `{...}` placeholder in a value made INPUT: a value parallel's inputs or its shell fill is unknown, so refused to a
    lane."""
    for _, own, _ in argument_commands(line)[0][:1]:
        prefix = {name: _PLACEHOLDER.sub(INPUT, value) for name, value in own.items() if name.isidentifier()}
        env_writes(ctx, words, cwd, envs, prefix)


def judge_parallel(ctx, words: list[str], lines: list[str], cwd: str | None, envs: dict[str, str],
                   packages_only: bool) -> None:
    """Judges the lines `lines` (parallel_command) that the GNU parallel command `words` runs from `cwd` with the
    environment `envs`. With packages_only each is judged as written, under packages_only. Else the git commands in
    parallel's own arguments are judged first (inner_git), so their refusals name the argument, then each line in
    full, each `{...}` placeholder in it made INPUT; a line tokens() cannot read, which the shell cannot parse
    either, is judged under packages_only. The first line's VAR= prefix is judged by _parallel_writes."""
    if lines and not packages_only:
        inner_git(ctx, "parallel", words, cwd, envs)
    for line in lines:
        if packages_only or not _readable(line):
            ctx.check_command(ctx, line, cwd, True, envs)
        else:
            ctx.check_command(ctx, _PLACEHOLDER.sub(INPUT, line), cwd, False, envs)
    if lines and not packages_only:
        _parallel_writes(ctx, words, lines[0], cwd, envs)
