import os
from collections.abc import Iterator

from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.orc_git_paths import orc_git_paths
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_write_paths import staff_write_paths


def _words(sub, rest):
    if sub in ("restore", "checkout"):
        return orc_git_paths(sub, rest)
    if sub in ("add", "rm", "mv"):
        return rest[rest.index("--") + 1:] if "--" in rest else path_args(rest)
    return []


def git_write_paths(ctx, sub: str, rest: list[str], gcwd: str | None, *, workshop: bool) -> Iterator[tuple[str, str, bool]]:
    words = _words(sub, rest)
    for i, word in enumerate(words):
        destructive = sub != "add" and (sub != "mv" or i < len(words) - 1)
        if workshop:
            for path in staff_write_paths(ctx, word, gcwd, git=True, destructive=destructive):
                yield word, path, destructive
        elif word not in (".", ":/", "-A") and not word.startswith((":", "$")):
            if gcwd is not None or os.path.isabs(word):
                for reading in [word, glued_tilde(word)] if quoted_tilde(ctx, word) else [word]:
                    yield word, resolve(ctx, reading, gcwd), destructive
