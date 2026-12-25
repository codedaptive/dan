import re

from dan.hooks.zone_guard.quoted_tilde import quoted_tilde

_DIR_STACK = re.compile(r"~(?:[+-]\d*|\d+)(?:/|$)")


def unread_tilde(ctx, word: str) -> bool:
    return quoted_tilde(ctx, word) or _DIR_STACK.match(word) is not None
