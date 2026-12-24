import os

from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.segment_command import SegmentCommand
from dan.hooks.zone_guard.stdin_file import PIPED


def _plain(ctx, word, cwd):
    known = cwd is not None or os.path.isabs(ctx.expand(word))
    literal = not word.startswith("-") and not any(c in word for c in "$`*?[{")
    return known and literal and not quoted_tilde(ctx, word)


def _ends_line(ctx, path):
    """True when `path` is a regular file the guard can read whose last byte is a newline. A FIFO or a device is
    never opened (os.path.isfile first), so the guard cannot hang on one; an empty file has no last byte."""
    if not ctx.isfile(path):
        return False
    try:
        return ctx.tail(path, 1) == b"\n"
    except OSError:
        return False


def pipe_stdins(ctx, sources: list[int | str], commands: list[SegmentCommand], starts: list[str | None],
                target: SegmentCommand) -> list:
    if not sources:
        return []
    if target.opaque:
        return [PIPED]
    return [sin for source in sources for sin in _source_stdins(ctx, source, commands, starts)]


def _source_stdins(ctx, source, commands, starts):
    if not isinstance(source, int):
        return [PIPED]
    cwd, files = starts[source], commands[source].files
    if not files or not all(_plain(ctx, f, cwd) for f in files):
        return [PIPED]
    paths = [resolve(ctx, f, cwd) for f in files]
    return paths if all(_ends_line(ctx, p) for p in paths[:-1]) else [PIPED]
