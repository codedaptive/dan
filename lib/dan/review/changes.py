"""Review changes."""
import re
from collections import Counter
from collections.abc import Callable


HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def _header_path(line: str) -> str:
    """The path of a "--- a/x" or "+++ b/x" header line, its a/ or b/ prefix dropped."""
    path = line[4:].rstrip("\n")
    return path[2:] if path[:2] in ("a/", "b/") else path


def diff_ranges(diff: str) -> dict[str, list[tuple[int, int]]]:
    """{path: [(start, end)]} of the new-side lines each file's hunks cover, in diff order."""
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = None
    lines = diff.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("--- ") and index + 1 < len(lines) and lines[index + 1].startswith("+++ "):
            new = lines[index + 1]
            current = None if new == "+++ /dev/null" else _header_path(new)
            ranges.setdefault(current or _header_path(line), [])
        elif current and (hunk := HUNK.match(line)):
            start, count = int(hunk[1]), int(hunk[2] if hunk[2] is not None else 1)
            ranges[current].append((start, start + max(count, 1) - 1))
    return ranges


def own_plus(plus: dict, own: dict | None) -> dict:
    """plus with each path's lines cut to those also in own; plus unchanged when own is None (no own diff)."""
    if own is None:
        return plus
    return {path: lines & own.get(path, set()) for path, lines in plus.items()}


def _matches(path: str, line: int | None, ranges: dict[str, list[tuple[int, int]]], shared: int) -> bool:
    """The entry with ranges changed path, and the frame's line is unknown or inside its ranges, or its file is
    shared or deleted (shared: how many entries changed path)."""
    if path not in ranges:
        return False
    return line is None or shared > 1 or not ranges[path] or any(start <= line <= end for start, end in ranges[path])


def batch_culprits(frames: list[list], changes: dict[str, dict[str, list[tuple[int, int]]]]) -> dict[str, list[list]]:
    """{entry key: its matched frames} for the entries of changes (key -> diff_ranges) that any frame matches, in
    changes' order, each entry's frames in their given order."""
    shared = Counter(path for ranges in changes.values() for path in ranges)
    culprits = {}
    for key, ranges in changes.items():
        matched = [[path, line] for path, line in frames if _matches(path, line, ranges, shared[path])]
        if matched:
            culprits[key] = matched
    return culprits


def lane_moved_tips(members: list[tuple[str, str]],
                    head_of: Callable[[str], str | None]) -> list[tuple[str, str, str]]:
    """(wo, head, queued tip) for each member, in order, whose branch has a head that is not its queued tip; a member
    with no branch head (None or empty) is not counted as moved."""
    return [(wo, head, tip) for wo, tip in members if (head := head_of(wo)) and head != tip]


def moved_reason(moved: list[tuple[str, str, str]]) -> str:
    """The same member order and abbreviated revisions in a hold and its refusal."""
    return "branches moved past their queued tips: " + ", ".join(
        f"{wo} {tip[:10]} -> {head[:10]}" for wo, head, tip in moved)
