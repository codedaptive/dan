import os
from collections.abc import Iterator

from dan.hooks.zone_guard.orc_git_paths import orc_git_paths
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.workshop_word_paths import workshop_word_paths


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
            for path in workshop_word_paths(ctx, word, gcwd, git=True, destructive=destructive):
                yield word, path, destructive
        elif word not in (".", ":/", "-A") and not word.startswith((":", "$")):
            if gcwd is not None or os.path.isabs(word):
                yield word, resolve(ctx, word, gcwd), destructive
