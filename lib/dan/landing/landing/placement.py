from __future__ import annotations

import re
from pathlib import Path

import dan.landing.landing.attribution as landing_attribution
import dan.landing.landing.membership as landing_membership
from dan.landing.folders.index import index_root
from dan.landing.folders.index_tool import index_tool
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

# A `<path>:<line>` token in a G7 failure's text.
PLACE = r"([^\s:]+):(\d+)"


def unowned_failure(ports: LandingPorts, team: Team, folder: Path, rec: dict, failure: str) -> list[str]:
    """The members of a landing (a batch, or one squash) a G7 failure goes back to by SPEC v5.5 §8 step 3's third
    tier, after the name tier (removed_name_members) and the owner tier: failing_members asks it for a failure that
    names no removed item and whose path has no specific owner (specific_owner), or whose owner has no squash in the
    landing.

    V55-BATCH-1 (Bob via creator #4703, Orc #4704; Orc #4728 for the two edge cases). This function is the one place
    that holds that tier: every member whose changed lines lie on the failing test's path, by change ID in batch order.
    The frames are the failure text's `<path>:<line>` tokens: the first, which starts the text (fail_batch and
    fail_landing split placeless failures off before this runs), is the failing test's file:line, any more its stack.
    With a CodeGraph database (.codegraph/codegraph.db) under the root index_root picks (folder, or team.repo when
    folder has no .codegraph or only a ccting index), and the CLI on PATH, the path is the innermost function enclosing
    each frame and each callee of the one enclosing the first (function_ranges, failing_test_callees), each from the
    index's real start and end lines, and a member is on it when one of its diff hunks (squash_hunks) overlaps one of
    those functions. Without that database or the CLI, or when a CodeGraph read cannot answer, the frames alone
    decide, by file: a member is on the path when its own diff (squash_hunks, not the record's "changed", which also
    lists CodeGraph dependents) changed a file a frame names, and one line says so. Two or more members on the path:
    all of them. None: the result is [], and off_path_failure decides by the base run
    whether a fix-forward is filed for it."""
    frames = [(path, int(line)) for path, line in re.findall(PLACE, failure)]
    members = landing_membership.landing_members(rec)
    ranges = _path_ranges(ports, team, folder, frames)
    if ranges is None:
        ports.emit(f"{_why_frames(ports, team, folder)}: matched on the failure's stack frames alone")
        files = {path for path, _ in frames}
        on_path = [
            m["change_id"]
            for m in members
            if files.intersection(landing_attribution.squash_hunks(ports, team, m["commit"]))
        ]
    else:
        on_path = [
            m["change_id"]
            for m in members
            if _overlaps(landing_attribution.squash_hunks(ports, team, m["commit"]), ranges)
        ]
    return on_path


def _path_ranges(
    ports: LandingPorts, team: Team, folder: Path, frames: list[tuple[str, int]]
) -> dict[str, list[tuple[int, int]]] | None:
    """The line ranges, by file, of the functions on the failing test's path: the innermost function enclosing each
    frame and each callee, from the index's real start and end lines. None when the root index_root picks has no
    .codegraph/codegraph.db (a broken symlink counts as one), without the CLI, or when one of the reads cannot
    answer."""
    index = index_root(ports, team, folder) / ".codegraph" / "codegraph.db"
    if not (ports.files.exists(index) or ports.files.is_link(index)) or not ports.which(ports.graph):
        return None
    callees = landing_attribution.failing_test_callees(ports, team, folder, *frames[0])
    if callees is None:
        return None
    ranges: dict[str, list[tuple[int, int]]] = {}
    for path, line in [*frames, *callees]:
        innermost = landing_attribution.function_ranges(ports, team, folder, path, line)
        if innermost is None:
            return None
        ranges.setdefault(path, []).extend((first, last) for _, first, last in innermost)
    return ranges


def _why_frames(ports: LandingPorts, team: Team, folder: Path) -> str:
    index = index_root(ports, team, folder) / ".codegraph" / "codegraph.db"
    if ports.files.exists(index) or ports.files.is_link(index):
        if not ports.which(ports.graph):
            return "codegraph not installed"
    else:
        _, label, why = index_tool(ports, folder, ting_folder=True)
        if label == "ccting":
            return f"Ting index in {folder}: ranges not read"
        if why == "ccting not installed":
            return why
    return f"no CodeGraph index in {folder}"


def _overlaps(hunks: dict[str, list[tuple[int, int]]], ranges: dict[str, list[tuple[int, int]]]) -> bool:
    """Whether a hunk of a file lies at least partly inside a function range of the same file."""
    return any(
        first <= high and low <= last
        for path, spans in hunks.items()
        for first, last in spans
        for low, high in ranges.get(path, [])
    )


def placed_failures(ports: LandingPorts, team: Team, rec: dict, failures: list[str]) -> tuple[list[str], list[str]]:
    """G7's failures split, each part in the order given (SPEC v5.5 §8 step 3): (placed, placeless). Placed are those
    that start `<path>:<line>` and those whose missing item (missing_name) a member's diff removed
    (removed_name_members); failing_members routes them. Placeless are the rest, which name no place and lie on no
    squash: fail_landing and fail_batch owe them in OWED_FILE at once, and the next filing files them to orc (SPEC
    v5.5 §11). Nothing is owed or filed here."""
    placed, placeless = [], []
    for failure in failures:
        placed_one = re.match(PLACE, failure) or _removed_by_member(ports, team, rec, failure)
        (placed if placed_one else placeless).append(failure)
    return placed, placeless


def _removed_by_member(ports: LandingPorts, team: Team, rec: dict, failure: str) -> bool:
    """Whether the failure names a missing item that some member's diff removes."""
    name = landing_attribution.missing_name(failure)
    return bool(name and landing_attribution.removed_name_members(ports, team, rec, name))
