from __future__ import annotations

from collections.abc import Mapping

from dan.model.branch_line import BranchLine
from dan.model.errors import ManifestError


def _name(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _candidate(entry: Mapping, key: str) -> str | None:
    candidate = entry.get("candidate")
    if candidate is not None and not _name(candidate):
        raise ManifestError(f"{key}.candidate must be a non-empty string")
    return candidate


def _line(index: int, entry: object) -> BranchLine:
    key = f"branches.lines[{index}]"
    if not isinstance(entry, Mapping):
        raise ManifestError(f"{key} must be a table")
    if "main" in entry:
        raise ManifestError(f"{key}.main is not allowed")
    develop = entry.get("develop")
    if not _name(develop):
        raise ManifestError(f"{key}.develop must be a non-empty string")
    return BranchLine(develop, _candidate(entry, key))


def branch_lines(m: Mapping) -> list[BranchLine]:
    branches = m.get("branches", {})
    if not isinstance(branches, Mapping):
        raise ManifestError("branches must be a table")
    candidate = _candidate(branches, "branches")
    if "lines" not in branches:
        return [BranchLine(m.get("base", "main"), candidate)]
    lines = branches["lines"]
    if not isinstance(lines, list) or not lines:
        raise ManifestError("branches.lines must be a non-empty array of tables")
    result: list[BranchLine] = []
    for index, entry in enumerate(lines):
        line = _line(index, entry)
        if any(seen.develop == line.develop for seen in result):
            raise ManifestError(f"branches.lines[{index}].develop {line.develop!r} is listed twice")
        result.append(line)
    return result
