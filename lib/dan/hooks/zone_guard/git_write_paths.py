import os
from collections.abc import Iterator

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.git_write_words import git_write_words
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.lane_top import lane_top
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.orc_pathspec import orc_pathspec
from dan.hooks.zone_guard.pathspec_magic import pathspec_magic
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_write_paths import staff_write_paths
from dan.hooks.zone_guard.tilde_readings import tilde_readings


def _plain_path(ctx, reading: str, gcwd: str | None) -> str | None:
    if gcwd is None and not os.path.isabs(ctx.expand(reading)):
        return None
    if not GLOB_CHARS.isdisjoint(reading):
        return orc_pathspec(ctx, reading, "/" if gcwd is None else resolve(ctx, gcwd, ctx.SWT))
    return resolve(ctx, reading, gcwd)


def _adds_tree(rest: list[str]) -> bool:
    for option in rest:
        if option == "--":
            break
        if option in ("--all", "--update"):
            return True
        if option.startswith("-") and not option.startswith("--") and ("A" in option or "u" in option):
            return True
    return False


def _pathspec_file(option: str) -> bool:
    name = option.partition("=")[0]
    return name.startswith("--pathspec-f") and (
        "--pathspec-from-file".startswith(name) or "--pathspec-file-nul".startswith(name))


def _refuse_pathspec_file(sub: str, rest: list[str]) -> None:
    for option in rest:
        if option == "--":
            break
        if _pathspec_file(option):
            deny(f"git {sub} on `{option}`: the guard cannot read which paths the file names; "
                 "name the paths on the command line")


def _whole_lane_words(sub: str, rest: list[str], words: list[str]) -> list[str]:
    if sub in ("add", "rm"):
        _refuse_pathspec_file(sub, rest)
        if words and all("exclude" in pathspec_magic(word)[0] for word in words):
            words = [":/", *words]
    for word in words:
        if "$" in word:
            deny(f"git {sub} on `{word}`: the guard cannot read the path the $ names; "
                 "write the path out with no $")
    if sub == "add" and not words and _adds_tree(rest):
        return [":/"]
    return words


def _lane_paths(ctx, word: str, gcwd: str | None) -> Iterator[str | None]:
    if word.startswith(":"):
        folder = "/" if gcwd is None else resolve(ctx, gcwd, ctx.SWT)
        path = orc_pathspec(ctx, word, folder, top=lane_top(ctx, gcwd) or "/")
        if path is not None:
            yield None if gcwd is None else path
    elif not word.startswith("$"):
        for reading in tilde_readings(ctx, word):
            yield _plain_path(ctx, reading, gcwd)


def git_write_paths(ctx, sub: str, rest: list[str], gcwd: str | None, *,
                    workshop: bool) -> Iterator[tuple[str, str | None, bool]]:
    words = git_write_words(sub, rest)
    if not workshop and orc_only(ctx):
        words = _whole_lane_words(sub, rest, words)
    for i, word in enumerate(words):
        destructive = sub != "add" and (sub != "mv" or i < len(words) - 1)
        paths = (staff_write_paths(ctx, word, gcwd, git=True, destructive=destructive) if workshop
                 else _lane_paths(ctx, word, gcwd))
        for path in paths:
            yield word, path, destructive
