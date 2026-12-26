import os
from collections.abc import Iterator

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.zone_guard.orc_pathspec import orc_pathspec
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.session_value import session_value


def word_readings(ctx, word: str, cwd: str | None, *, git: bool,
                  line: str | None = None) -> Iterator[tuple[str, str | None, list[str] | str | None]]:
    """(part, its known value, result) for each word the braces of `word` expand to. The result is the list of paths
    the part names, empty for a pattern matching nothing; None when it cannot be read; or a str naming the cap it
    passed. Braces past their cap give one reading: the whole word, no known value, and a str."""
    parts = brace_words(word)
    if parts is None:
        yield word, None, "expands to too many words"
        return
    for part in parts:
        known = expand_target(ctx, part) if line is None else session_value(ctx, part, line)
        yield part, known, _read(ctx, known, cwd, git)


def _read(ctx, known, cwd, git):
    if not known or "`" in known or (cwd is None and not os.path.isabs(known)):
        return None
    if git and known.startswith(":"):
        path = orc_pathspec(ctx, known, cwd)
        return [path] if path else []
    matches = glob_matches(ctx, known, cwd)
    if isinstance(matches, str):
        return matches
    if git and not matches:
        matches = [known]
    return [resolve(ctx, path, cwd) for path in matches]
