"""owner_problems: the files of a repo that no lane owns, or that more than one owner claims."""
from interface.path_matches import path_matches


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
        owners = (("orchestrator",) if any(path_matches(rel, p) for p in orchestrator) else ()) + tuple(
            name for name, area in areas if any(path_matches(rel, p) for p in area))
        if len(owners) != 1:
            problems.append((rel, owners))
    return problems
