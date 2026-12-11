from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A `<path>:<line>` token in a G7 failure's text.
_FRAME = r"([^\s:]+):(\d+)"


def unowned_failure(team: Team, folder: Path, rec: dict, failure: str) -> list[str]:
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
    frames = [(path, int(line)) for path, line in host.re.findall(_FRAME, failure)]
    members = host.landing_members(rec)
    ranges = _path_ranges(team, folder, frames)
    if ranges is None:
        print(f"{_why_frames(team, folder)}: matched on the failure's stack frames alone")
        files = {path for path, _ in frames}
        on_path = [m["change_id"] for m in members if files.intersection(host.squash_hunks(team, m["commit"]))]
    else:
        on_path = [m["change_id"] for m in members if _overlaps(host.squash_hunks(team, m["commit"]), ranges)]
    return on_path


def _path_ranges(team: Team, folder: Path, frames: list[tuple[str, int]]) -> dict[str, list[tuple[int, int]]] | None:
    """The line ranges, by file, of the functions on the failing test's path: the innermost function enclosing each
    frame and each callee, from the index's real start and end lines. None when the root index_root picks has no
    .codegraph/codegraph.db (a broken symlink counts as one), without the CLI, or when one of the reads cannot
    answer."""
    index = host.index_root(team, folder) / ".codegraph" / "codegraph.db"
    if not host.os.path.lexists(index) or not host.shutil.which(host.CG):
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


def _why_frames(team: Team, folder: Path) -> str:
    """Why _path_ranges gave no ranges, for the fallback's line: the CLI is missing when the root index_root picks
    has a .codegraph/codegraph.db (a broken symlink counts as one), else no usable index."""
    index = host.index_root(team, folder) / ".codegraph" / "codegraph.db"
    if host.os.path.lexists(index) and not host.shutil.which(host.CG):
        return "codegraph not installed"
    return f"no CodeGraph index in {folder}"


def _overlaps(hunks: dict[str, list[tuple[int, int]]], ranges: dict[str, list[tuple[int, int]]]) -> bool:
    """Whether a hunk of a file lies at least partly inside a function range of the same file."""
    return any(first <= high and low <= last
               for path, spans in hunks.items() for first, last in spans for low, high in ranges.get(path, []))
