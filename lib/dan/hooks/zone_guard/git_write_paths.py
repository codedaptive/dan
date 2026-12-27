import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from dan.hooks.session import Session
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
    if sub == "add" and not words and _adds_tree(rest):
        return [":/"]
    return words


def _add_excludes(ctx: Session, words: list[str], gcwd: str | None) -> tuple[Path, ...]:
    top = lane_top(ctx, gcwd)
    if top is None:
        return ()
    folder = resolve(ctx, gcwd, ctx.SWT)
    excludes = []
    for word in words:
        magic, path = pathspec_magic(word)
        if "exclude" not in magic or magic - {"exclude", "top", "literal"}:
            continue
        if "literal" not in magic and not GLOB_CHARS.union("\\").isdisjoint(path):
            continue
        base = top if "top" in magic else folder
        excludes.append(Path(os.path.normpath(Path(base, path))))
    return tuple(excludes)


def _lane_paths(ctx, word: str, gcwd: str | None) -> Iterator[str | None]:
    if word.startswith(":"):
        folder = "/" if gcwd is None else resolve(ctx, gcwd, ctx.SWT)
        path = orc_pathspec(ctx, word, folder, top=lane_top(ctx, gcwd) or "/")
        if path is not None:
            yield None if gcwd is None else path
    elif not word.startswith("$"):
        for reading in tilde_readings(ctx, word):
            yield _plain_path(ctx, reading, gcwd)


@dataclass(frozen=True)
class _WritePaths:
    ctx: Session
    sub: str
    words: list[str]
    gcwd: str | None
    workshop: bool
    excludes: tuple[Path, ...]

    def __iter__(self) -> Iterator[tuple[str, str | None, bool]]:
        for i, word in enumerate(self.words):
            destructive = self.sub != "add" and (self.sub != "mv" or i < len(self.words) - 1)
            paths = (staff_write_paths(self.ctx, word, self.gcwd, git=True, destructive=destructive)
                     if self.workshop else _lane_paths(self.ctx, word, self.gcwd))
            for path in paths:
                yield word, path, destructive


def git_write_paths(ctx: Session, sub: str, rest: list[str], gcwd: str | None, *, workshop: bool) -> _WritePaths:
    words = git_write_words(sub, rest)
    excludes: tuple[Path, ...] = ()
    if not workshop and orc_only(ctx):
        words = _whole_lane_words(sub, rest, words)
        if sub == "add":
            excludes = _add_excludes(ctx, words, gcwd)
    return _WritePaths(ctx, sub, words, gcwd, workshop, excludes)
