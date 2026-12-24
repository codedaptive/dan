from dan.hooks.words.brace_words import brace_words
from dan.hooks.zone_guard.expand_target import expand_target


def brace_targets(ctx, word: str) -> list[tuple[str, str | None]] | None:
    parts = brace_words(word)
    if parts is None:
        return None
    return [(part, expand_target(ctx, part)) for part in parts]
