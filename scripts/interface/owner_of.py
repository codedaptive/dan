"""Which manifest lane owns a repo path."""
from dan.paths.patterns import lane_area, path_matches


def owner_of(rel: str, lanes: list[dict]) -> str | None:
    for lane in lanes:
        if any(path_matches(rel, pat) for pat in lane_area(lane)):
            return lane["name"]
    return None
