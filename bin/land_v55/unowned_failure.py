from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A `<path>:<line>` token in a G7 failure's text.
_FRAME = r"([^\s:]+):(\d+)"


def unowned_failure(team: Team, folder: Path, rec: dict, failure: str) -> list[str]:
    """The batch members a G7 failure goes back to when the failing code's zone has no squash in the batch.

    V55-BATCH-1 (Bob via creator #4703, Orc #4704; Orc #4728 for the two edge cases). This function is the one place
    that holds the rule: every member whose changed lines lie on the failing test's path, by change ID in batch order.
    The frames are the failure text's `<path>:<line>` tokens: the first, which starts the text (fail_batch checks
    it), is the failing test's file:line, any more its stack. With a CodeGraph index in folder, or in team.repo when
    folder has no .codegraph (read with the same relative paths), and the CLI on PATH, the path is the innermost
    function enclosing each frame and each callee of the one enclosing the first (function_ranges,
    failing_test_callees), each from the index's real start and end lines, and a member is on it when one of its diff
    hunks (squash_hunks) overlaps one of those functions. Without either index, or when a CodeGraph read cannot
    answer, the frames alone decide, by file: a member is on the path when it changed a file a frame
    names, and one line says so. Two or more members on the path: all of them. None: nothing goes back for it, the
    zone that owns the failing test's file (the orchestrator when none does) gets a REQUEST to fix it forward, one
    line says so, and the result is []."""
    frames = [(path, int(line)) for path, line in host.re.findall(_FRAME, failure)]
    members = host.landing_members(rec)
    ranges = _path_ranges(team, folder, frames)
    if ranges is None:
        print(f"no CodeGraph index in {folder}: matched on the failure's stack frames alone")
        files = {path for path, _ in frames}
        on_path = [m["change_id"] for m in members if files.intersection(m["changed"])]
    else:
        on_path = [m["change_id"] for m in members if _overlaps(host.squash_hunks(team, m["commit"]), ranges)]
    if not on_path:
        _fix_forward(team, frames[0], failure)
    return on_path


def _path_ranges(team: Team, folder: Path, frames: list[tuple[str, int]]) -> dict[str, list[tuple[int, int]]] | None:
    """The line ranges, by file, of the functions on the failing test's path: the innermost function enclosing each
    frame and each callee, from the index's real start and end lines. None when folder has no .codegraph (a symlink,
    broken or not, counts as one) and team.repo has none either, without the CLI, or when one of the reads cannot
    answer; a .codegraph in folder is read even when unusable, and team is read only when folder has none."""
    index = folder / ".codegraph"
    indexed = index.is_symlink() or index.exists() or (team.repo / ".codegraph").exists()
    if not indexed or not host.shutil.which(host.CG):
        return None
    callees = host.failing_test_callees(team, folder, *frames[0])
    if callees is None:
        return None
    ranges: dict[str, list[tuple[int, int]]] = {}
    for path, line in [*frames, *callees]:
        innermost = host.function_ranges(team, folder, path, line)
        if innermost is None:
            return None
        ranges.setdefault(path, []).extend((first, last) for _, first, last in innermost)
    return ranges


def _overlaps(hunks: dict[str, list[tuple[int, int]]], ranges: dict[str, list[tuple[int, int]]]) -> bool:
    """Whether a hunk of a file lies at least partly inside a function range of the same file."""
    return any(first <= high and low <= last
               for path, spans in hunks.items() for first, last in spans for low, high in ranges.get(path, []))


def _fix_forward(team: Team, frame: tuple[str, int], failure: str) -> None:
    """No member lies on the failure's path: the zone owning the failing test's file fixes it forward."""
    where = f"{frame[0]}:{frame[1]}"
    owner = host.owning_zone(team.zones, frame[0], host.in_scope) or "orc"
    team.notify(host.zone_coordinator(team, owner), "REQUEST",
                f"{where} failed in G7 ({failure}), and no squash in the landing batch changes a line on its path: "
                "nothing goes back for it; it is fixed forward in this zone's next squash")
    print(f"no squash in the batch lies on {where}'s path: back to zone/{owner}")
