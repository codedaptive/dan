"""Test folder kinds and changes that only move tests between groups."""
import re
from collections.abc import Callable, Iterable
from pathlib import PurePosixPath
from dan.paths.testfile_rules import is_test_file


KINDS = ("unit", "integration", "validation")


def folder_kind(rel: str) -> str | None:
    """The deepest folder of rel's parent named unit, integration or validation; None if none."""
    return next((part for part in reversed(PurePosixPath(rel).parent.parts) if part in KINDS), None)


GROUP_WORD = re.compile(r"\b(unit|integration|validation)\b")


def _rows(raw: str) -> list[tuple[str, str, str, str, str]]:
    """(old mode, new mode, status, old path, new path) of each `git diff --raw -z` row; one path means old == new."""
    fields = raw.split("\0")
    rows, i = [], 0
    while i < len(fields) and fields[i]:
        old_mode, new_mode, _, _, status = fields[i].lstrip(":").split(" ")
        two = status[0] in "RC"
        old, new = fields[i + 1], fields[i + 2 if two else i + 1]
        rows.append((old_mode, new_mode, status, old, new))
        i += 3 if two else 2
    return rows


def _gate_group(added: list[str], removed: list[str]) -> str | None:
    """The one group word the added lines name, when every changed line is a TEST_GROUP gate line."""
    if not added + removed or any("TEST_GROUP" not in line for line in added + removed):
        return None
    words = {word for line in added for word in GROUP_WORD.findall(line)}
    return words.pop() if len(words) == 1 else None


def _move(row, changed_lines, globs: list[str]) -> dict | None:
    old_mode, new_mode, status, old, new = row
    if status == "R100" and all(is_test_file(path, globs, include_folders=False) for path in (old, new)):
        group = folder_kind(new)
    elif (status == "M" and old_mode == new_mode and is_test_file(new, globs, include_folders=False)
          and folder_kind(new) is None):
        group = _gate_group(*changed_lines(new))
    else:
        return None
    return {"path": new, "from": old, "to": new, "group": group} if group else None


def test_moves(raw: str, changed_lines: Callable[[str], tuple[list[str], list[str]]], code: list[str],
               globs: Iterable[str] = ()) -> tuple[list[dict], list[str]]:
    """The test moves in `raw` (`git diff --raw -z -M100% --no-abbrev`), in its order, and `code` without the paths
    of every move into integration or validation.

    changed_lines(path) gives a modified file's (added, removed) lines; it is called only for a test file's M row with
    its mode unchanged and no group folder. globs are the team's `[land] test_globs`.
    """
    globs = list(globs)
    moves = [move for row in _rows(raw) if (move := _move(row, changed_lines, globs))]
    gone = {path for move in moves if move["group"] != "unit" for path in (move["from"], move["to"])}
    return moves, [path for path in code if path not in gone]


def owe_test_moves(entry: dict, moves: list[dict], zone_of: Callable[[str], str]) -> None:
    """Mark `entry` as owing integration for each move into integration, in place: its path appended to "files" and
    zone_of(path) added to "zones" (both without duplicates; zones kept sorted, as queue_entry sorts them)."""
    for move in moves:
        if move["group"] != "integration":
            continue
        entry["integration"] = "owed"
        files = entry.setdefault("files", [])
        if move["path"] not in files:
            files.append(move["path"])
        entry["zones"] = sorted(set(entry.get("zones", [])) | {zone_of(move["path"])})
