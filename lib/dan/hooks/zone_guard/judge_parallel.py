import os

from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.env_writes import env_writes
from dan.hooks.zone_guard.inner_git import FILLED


def _runs_make(line):
    """Whether the program of `line`, its first word after its VAR= prefix and wrappers (strip_prefix), is make or
    gmake; False for a line tokens() cannot read."""
    try:
        program = strip_prefix(tokens(line))[1][:1]
    except ValueError:
        return False
    return bool(program) and os.path.basename(program[0]) in ("make", "gmake")


def _parallel_writes(ctx, words, line, cwd, envs):
    """Judges (env_writes) the VAR= prefix that starts the line `line` the parallel command `words` runs, each
    `{...}` placeholder in a value made INPUT: a value parallel's inputs or its shell fill is unknown, so refused to a
    lane."""
    for _, own, _ in argument_commands(line)[0][:1]:
        prefix = {name: FILLED.sub(INPUT, value) for name, value in own.items() if name.isidentifier()}
        env_writes(ctx, words, cwd, envs, prefix)


def judge_parallel(ctx, words: list[str], lines: list[str], cwd: str | None, envs: dict[str, str],
                   packages_only: bool) -> None:
    """Judges the lines `lines` (parallel_command) that the GNU parallel command `words` runs from `cwd` with the
    environment `envs`. Without packages_only, a line that runs make (_runs_make) is judged in full, each `{...}`
    placeholder in it made INPUT, and the first line's VAR= prefix is judged by _parallel_writes. Every other line is
    judged as written, under packages_only."""
    for line in lines:
        if not packages_only and _runs_make(line):
            ctx.check_command(ctx, FILLED.sub(INPUT, line), cwd, False, envs)
        else:
            ctx.check_command(ctx, line, cwd, True, envs)
    if lines and not packages_only:
        _parallel_writes(ctx, words, lines[0], cwd, envs)
