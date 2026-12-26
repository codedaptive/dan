from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.glob_matches import glob_matches
from dan.hooks.zone_guard.expand_target import expand_target


def spread_words(ctx, words: list[str], cwd: str | None) -> list[str]:
    """`words` as the shell hands them on, braces expanded and patterns matched; a word that is unknown, matches
    nothing or passes a cap stays as written."""
    spread = []
    for word in words:
        for part in brace_words(word) or [word]:
            known = expand_target(ctx, part)
            matches = None if known is None else glob_matches(ctx, known, cwd)
            spread += matches if isinstance(matches, list) and matches else [part]
    return spread
