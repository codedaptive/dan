"""Which manifest lane owns a repo path."""
from interface.path_matches import path_matches


def owner_of(rel: str, lanes: list[dict]) -> str | None:
    """The first lane (manifest order) whose path (unless "." or "") or one of whose owns covers rel, else None."""
    for lane in lanes:
        own = list(lane.get("owns", []))
        if lane.get("path", ".") not in (".", ""):
            own.append(lane["path"])
        if any(path_matches(rel, pat) for pat in own):
            return lane["name"]
    return None
