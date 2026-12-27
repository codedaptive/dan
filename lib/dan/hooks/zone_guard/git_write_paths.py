import os
from collections.abc import Iterator

from dan.hooks.zone_guard.lane_top import lane_top
from dan.hooks.zone_guard.orc_git_paths import orc_git_paths
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_write_paths import staff_write_paths
from dan.hooks.zone_guard.tilde_readings import tilde_readings


def _words(sub, rest):
    if sub in ("restore", "checkout"):
        return orc_git_paths(sub, rest)
    if sub in ("add", "rm", "mv"):
        return rest[rest.index("--") + 1:] if "--" in rest else path_args(rest)
    return []


def _lane_paths(ctx, word: str, gcwd: str | None) -> Iterator[str | None]:
    if word == ":/":
        yield lane_top(ctx, gcwd)
    elif word != "-A" and not word.startswith((":", "$")):
        for reading in tilde_readings(ctx, word):
            known = gcwd is not None or os.path.isabs(ctx.expand(reading))
            yield resolve(ctx, reading, gcwd) if known else None


def git_write_paths(ctx, sub: str, rest: list[str], gcwd: str | None, *,
                    workshop: bool) -> Iterator[tuple[str, str | None, bool]]:
    words = _words(sub, rest)
    for i, word in enumerate(words):
        destructive = sub != "add" and (sub != "mv" or i < len(words) - 1)
        paths = (staff_write_paths(ctx, word, gcwd, git=True, destructive=destructive) if workshop
                 else _lane_paths(ctx, word, gcwd))
        for path in paths:
            yield word, path, destructive
