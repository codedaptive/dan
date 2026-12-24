"""composed_own_lines: the composed file's lines that one set source's own diff added or changed."""

from __future__ import annotations

import re
from pathlib import Path

from dan.landing.checks.record import git_stdout
from dan.ports.landing import LandingPorts

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def composed_own_lines(ports: LandingPorts, checkout: Path, base: str, pin: str, path: str) -> set[int]:
    """The line numbers of path in checkout's HEAD that the source's own diff (base to pin) added or changed; a line
    the merge changed is not carried. Raises RuntimeError when git fails (git_stdout)."""
    own = [line for _, _, start, count in _hunks(_diff(ports, checkout, base, pin, path))
           for line in range(start, start + count)]
    if not own:
        return set()
    merged = _hunks(_diff(ports, checkout, pin, "HEAD", path))
    return {moved for line in own if (moved := _moved(line, merged)) is not None}


def _diff(ports: LandingPorts, checkout: Path, old: str, new: str, path: str) -> str:
    return git_stdout(ports, checkout, "diff", "-U0", "--no-ext-diff", "--no-color", old, new, "--", path)


def _hunks(diff: str) -> list[tuple[int, int, int, int]]:
    """(old start, old count, new start, new count) of each hunk header in a `git diff -U0`; a missing count is 1."""
    return [
        (int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1))
        for m in map(_HUNK.match, diff.splitlines()) if m
    ]


def _moved(line: int, hunks: list[tuple[int, int, int, int]]) -> int | None:
    """line's number on the new side of hunks, or None when a hunk's old side holds it."""
    offset = 0
    for old, old_count, _, new_count in hunks:
        first = old if old_count else old + 1
        if line < first:
            break
        if line < first + old_count:
            return None
        offset += new_count - old_count
    return line + offset
