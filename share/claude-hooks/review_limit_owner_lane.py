"""The lane that owns a worktree, by team.json's lanes (the manifest's [[lanes]]), for the owner of a
security finding the review-limit hook records (SPEC-tatertot-stage4 §4.2).

The lane is the one whose path is the session's zone (CODETEAM_ZONE). Two lanes can share a path:
on codeteam-jj, cli and zone are both "." and differ only in what they own. So when several lanes
match the path, the one whose owns equals the session's (CODETEAM_OWNS) is the owner. CODETEAM_OWNS
is the copy taken at launch and a promote can change the lane's owns in team.json since, so with no
exact match the one lane sharing the most owns entries with it (at least one) is the owner; a tie
or no overlap gives no owner rather than a guess. Paths and owns entries are compared stripped of
whitespace and "/", as lane_walls.py normalises them; an empty path is the repo root ".".
"""


def _path(value) -> str:
    return str(value).strip().strip("/") or "."


def _owns(entries) -> tuple[str, ...]:
    return tuple(x for x in (str(e).strip().strip("/") for e in entries) if x)


def owner_lane(lanes, zone: str, owns) -> str | None:
    """The name of the one lane at zone (several: the one with the same owns, else the one with the
    most owns in common), else None."""
    if not isinstance(lanes, dict):
        return None
    candidates = [(name, lane) for name, lane in lanes.items()
                  if isinstance(lane, dict) and _path(lane.get("path", "")) == _path(zone)]
    if len(candidates) == 1:
        return candidates[0][0]
    wanted = _owns(owns)
    matches = [name for name, lane in candidates if _owns(lane.get("owns", ())) == wanted]
    if len(matches) == 1:
        return matches[0]
    if matches:
        return None
    shared = {name: len(set(_owns(lane.get("owns", ()))) & set(wanted)) for name, lane in candidates}
    best = max(shared.values(), default=0)
    top = [name for name, n in shared.items() if n == best]
    return top[0] if best > 0 and len(top) == 1 else None
