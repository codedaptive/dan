"""owner_problems: the files of a repo that no lane owns, or that more than one owner claims."""
import fnmatch


def _matches(rel: str, pat: str) -> bool:
    # The rule of share/lane_walls.py `_matches` (that lane's private helper, so not imported):
    # rel is pat, is under the folder pat, or matches the glob pat; fnmatchcase lets `*` cross "/".
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)


def _area(lane: dict) -> list[str]:
    # A lane's area: its zone folder unless it is the whole repo ("" or "."), plus its `owns`.
    path = str(lane.get("path", "")).strip("/")
    return ([path] if path not in ("", ".") else []) + [str(o).strip("/") for o in lane.get("owns", [])]


def owner_problems(manifest: dict, files: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    """Each file, sorted, whose owner count is not exactly one, with its owners in manifest order.
    The orchestrator counts as an owner through orchestrator_owns, so a file only it covers is fine
    and a file it and a lane both cover is reported with "orchestrator" first."""
    orchestrator = [str(o).strip("/") for o in manifest.get("orchestrator_owns", [])]
    areas = [(lane["name"], _area(lane)) for lane in manifest.get("lanes", [])]
    problems = []
    for rel in sorted(files):
        owners = (("orchestrator",) if any(_matches(rel, p) for p in orchestrator) else ()) + tuple(
            name for name, area in areas if any(_matches(rel, p) for p in area))
        if len(owners) != 1:
            problems.append((rel, owners))
    return problems
