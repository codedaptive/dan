from collections.abc import Iterator

from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.unplaced_word import unplaced_word


def patch_readings(ctx, args: list[str]) -> Iterator[list[str]]:
    expanded, literal = [], []
    for word in args:
        if not word.startswith("~"):
            expanded.append(word)
            literal.append(word)
            continue
        home = word if unplaced_word(word) else ctx.expand(word)
        expanded.append(home)
        literal.append(glued_tilde(word) if quoted_tilde(ctx, word) else home)
    yield expanded
    if literal != expanded:
        yield literal
