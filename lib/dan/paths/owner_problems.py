"""owner_problems: the files of a repo that no lane owns, or that more than one owner claims."""
from dan.paths.patterns import lane_area, path_matches


def owner_problems(manifest: dict, files: list[str]) -> list[tuple[str, tuple[str, ...]]]:
    """Each file, sorted, whose owner count is not exactly one, with its owners in manifest order.
    The orchestrator counts as an owner through orchestrator_owns, so a file only it covers is fine
    and a file it and a lane both cover is reported with "orchestrator" first."""
    orchestrator = [str(o).strip("/") for o in manifest.get("orchestrator_owns", [])]
    areas = [(lane["name"], lane_area(lane)) for lane in manifest.get("lanes", [])]
    problems = []
    for rel in sorted(files):
        owners = (("orchestrator",) if any(path_matches(rel, p) for p in orchestrator) else ()) + tuple(
            name for name, area in areas if any(path_matches(rel, p) for p in area))
        if len(owners) != 1:
            problems.append((rel, owners))
    return problems
