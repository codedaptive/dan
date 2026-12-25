from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde


def tilde_readings(ctx, word: str) -> list[str]:
    return [word, glued_tilde(word)] if quoted_tilde(ctx, word) else [word]
