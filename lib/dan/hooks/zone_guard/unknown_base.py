import os

from dan.hooks.zone_guard.unread_tilde import unread_tilde


def unknown_base(ctx, word: str, base: str | None) -> bool:
    return base is None and (unread_tilde(ctx, word) or not os.path.isabs(ctx.expand(word)))
