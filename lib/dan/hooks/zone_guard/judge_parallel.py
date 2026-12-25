import os

from dan.hooks.words.joined_line import joined_line
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.argument_commands import argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.env_writes import env_writes
from dan.hooks.zone_guard.inner_git import FILLED
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def _runs_make(line):
    """Whether make or gmake is the program of any command of `line` (segments), read past its shell keywords, VAR=
    prefix and wrappers (strip_keywords, strip_prefix), or of the line such a command runs (`sh -c`, `env -S`,
    xargs), at any depth; False for a line tokens() cannot read."""
    try:
        commands = [strip_prefix(strip_keywords(segment)) for segment in segments(tokens(line))]
    except ValueError:
        return False
    for envs, words in commands:
        inner = [joined_line(envs[key], words) for key in (" split", " shell") if key in envs]
        if any(map(_runs_make, inner)) or (not inner and os.path.basename("".join(words[:1])) in ("make", "gmake")):
            return True
    return False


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
    environment `envs`, which is also the prefix handed to each line's commands, so make's checks see its ZONE_TEST.
    Without packages_only, a line that runs make in any of its commands (_runs_make) is judged in full, each `{...}`
    placeholder in it made INPUT, and the first line's VAR= prefix is judged by _parallel_writes. Every other line is
    judged as written, under packages_only."""
    for line in lines:
        if not packages_only and _runs_make(line):
            ctx.check_command(ctx, FILLED.sub(INPUT, line), cwd, False, envs, handed=envs)
        else:
            ctx.check_command(ctx, line, cwd, True, envs, handed=envs)
    if lines and not packages_only:
        _parallel_writes(ctx, words, lines[0], cwd, envs)
