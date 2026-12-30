from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import PurePosixPath


def ting_reason_unreadable(reason: dict, files: set[str], tracked: Callable[[], list[str]]) -> str | None:
    kind, detail = reason["kind"], reason["detail"]
    if kind == "not-indexed":
        return _not_indexed_unreadable(detail, files)
    if kind == "unresolved":
        return _unresolved_unreadable(detail, tracked)
    return f"{kind}: {detail}"


def _not_indexed_unreadable(detail: str, files: set[str]) -> str | None:
    listed, _, tail = detail.partition(": ")
    names = _names(tail)
    if missing := files.intersection(names):
        return f"not in the index: {', '.join(sorted(missing))}"
    if cut := _cut_entry(names):
        return f"the not-indexed list is cut ({cut})"
    if not names and listed.partition(" ")[0] != "0":
        return f"{listed} names no file"
    return None


def _unresolved_unreadable(detail: str, tracked: Callable[[], list[str]]) -> str | None:
    names = _names(detail.partition(" named ")[2])
    if cut := _cut_entry(names):
        return f"the unresolved list is cut ({cut})"
    for name in names:
        if _in_repository(name, tracked()):
            return f"unresolved reference {name} is inside the repository"
    return None


def _names(tail: str) -> list[str]:
    return [name for name in tail.split(", ") if name]


def _cut_entry(names: list[str]) -> str | None:
    return next((name for name in names if re.fullmatch(r"\+\d+ more", name)), None)


def _in_repository(name: str, tracked: list[str]) -> bool:
    module = name.replace(".", "/")
    return any(
        name in (path, PurePosixPath(path).name)
        or f"/{PurePosixPath(path).with_suffix('')}".endswith(f"/{module}")
        for path in tracked
    )
