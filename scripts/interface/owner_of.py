"""Which manifest lane owns a repo path."""
import fnmatch


def _matches(rel: str, pat: str) -> bool:
    # The same rule as share/lane_walls.py's walls (equal, under the folder, or the glob, case-sensitive),
    # written out here because that helper is private to its module.
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)


def owner_of(rel: str, lanes: list[dict]) -> str | None:
    """The first lane (manifest order) whose path (unless "." or "") or one of whose owns covers rel, else None."""
    for lane in lanes:
        own = list(lane.get("owns", []))
        if lane.get("path", ".") not in (".", ""):
            own.append(lane["path"])
        if any(_matches(rel, pat) for pat in own):
            return lane["name"]
    return None
