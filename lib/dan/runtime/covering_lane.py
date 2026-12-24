from collections.abc import Callable, Iterable
from os.path import normpath

from dan.paths.patterns import lane_area, path_matches
from dan.runtime.lane_declared import glob_owns


def _covering_lane(name: str, candidates: dict, globs: list) -> str | None:
    path = normpath(candidates[name]["path"] or ".")
    matches = [(glob, owns) for glob, owns in globs if glob_owns(glob, name, path)]
    if not matches:
        return None
    for owner, entry in candidates.items():
        if owner == name:
            continue
        areas = set(lane_area(entry))
        for glob, inherited in matches:
            owned = areas - inherited if glob_owns(glob, owner, entry.get("path", "")) else areas
            if any(path_matches(path, area) for area in owned):
                return owner
    return None


def drop_covered(names: Iterable[str], candidates: dict, lane_specs: list) -> dict[str, str]:
    globs = [(spec["glob"], set(lane_area({"owns": spec.get("owns")}))) for spec in lane_specs if "glob" in spec]
    return {
        name: owner for name in names
        if (owner := _covering_lane(name, candidates, globs)) is not None
    }


def say_covered(covered: dict[str, str], say: Callable[[str], None]) -> None:
    for name, owner in covered.items():
        say(f"lanes: {name} is covered by lane {owner}; not added")
