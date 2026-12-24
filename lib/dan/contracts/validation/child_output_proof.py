import re
from pathlib import Path

import pytest

_PARENT_SEGMENT = re.compile(r"(?<![\w.-])\.\.(?![\w.-])")


def _terminator(line: str, i: int) -> bool:
    return line[i] in "'\"`()[]{}<>|;,=" or line.startswith(":/", i)


def _boundary(line: str, i: int) -> bool:
    return i < 0 or i == len(line) or line[i].isspace() or line[i] == "/" or _terminator(line, i)


def _root_end(line: str, start: int, roots: tuple[str, ...]) -> int:
    for root in roots:
        end = start + len(root)
        if line.startswith(root, start) and line.startswith("/", end):
            return _path_end(line, end)
    return start


def _path_end(line: str, end: int) -> int:
    while end < len(line):
        if line[end] == " ":
            while line.startswith(" ", end):
                end += 1
            if end == len(line) or not line[end].isalnum():
                break
        elif not (line[end].isalnum() or line[end] in "._-/"):
            break
        end += 1
    return end


def _url_end(line: str, scheme: str, host: int, roots: tuple[str, ...]) -> int:
    end = host
    while not _boundary(line, end):
        end += 1
    if scheme.lower() not in ("http", "https"):
        if not line.startswith("/", end):
            return 0
        return _root_end(line, end, roots)
    if host == end:
        return 0
    while end < len(line) and not line[end].isspace() and not _terminator(line, end):
        end += 1
    return end


def _url_positions(line: str, roots: tuple[str, ...]) -> set[int]:
    covered: set[int] = set()
    for scheme in re.finditer(r"[a-zA-Z0-9+.-]+", line):
        if line.startswith("://", scheme.end()):
            end = _url_end(line, scheme.group(), scheme.end() + 3, roots)
            covered.update(range(scheme.start(), end))
    return covered


def _uncovered(line: str, roots: tuple[str, ...]) -> int | None:
    covered = _url_positions(line, roots)
    for i, char in enumerate(line):
        if char == "/" and i not in covered:
            end = _root_end(line, i, roots)
            if end == i:
                return i
            covered.update(range(i, end))
        if _PARENT_SEGMENT.match(line, i):
            return i - 1 if i and line[i - 1] == "/" else i
    return None


def child_output_proof(root: Path, output: str) -> None:
    resolved = str(root.resolve())
    roots: tuple[str, ...] = (resolved,)
    short = resolved.removeprefix("/private")
    if re.match(r"^/(var|tmp|etc)(/|$)", short):
        roots = (short, str(Path("/private") / short.lstrip("/")))
    for line in output.splitlines():
        start = _uncovered(line, roots)
        if start is not None:
            pytest.fail(f"Scratch child named a path outside {resolved}: {line[start:]}")
