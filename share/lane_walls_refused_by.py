"""lane_walls_refused_by: lane_walls' refused_by, who owns a path a lane may not edit.

lane_walls loads this file by path with `host`, a live view of lane_walls' namespace, and binds refused_by on itself;
it reads lane_walls' names (Walls, ORCHESTRATOR, _matches, _area) through host, never by import.
"""


def refused_by(rel: str, walls: host.Walls) -> str | None:
    """None when walls.lane may edit rel; else the name of what owns it.

    It returns the owner, not a bool, because push-up lists each refused path with the lane,
    or the orchestrator, that owns it; the guard needs only None against not None.

    The orchestrator owns, ahead of every rule below (own area, own `owns`, own reference docs,
    lockfiles), any path that matches an entry of walls.orchestrator_owns (S-8) the way `owns`
    matches (the folder and what is under it, an exact file, or a glob), or matches one with
    case folded on both sides (Walls.orchestrator_owned). This holds for every lane: zoned,
    walled or whole-repo.

    Next, every lane (zoned, walled or whole-repo) may edit a path that matches an entry of
    walls.lane_shared the same way, case exact (Walls.lane_shared_path), ahead of every rule
    below: so a listed path is let through even when it is a reference doc another lane's name
    claims (S-7) or lies in another lane's area.

    Otherwise allowed: a lockfile anywhere, a path in the lane's area, the lane's own reference docs. A
    walled lane's area does not include a reference doc named for another lane (S-7): that
    goes to the owner, found by rule a below.
    The owner of anything else, first that applies:
      a. a reference doc: the lane whose zone is the one zone_docs names for it (the
         orchestrator when no lane has that zone), else the lane whose zone name it carries;
      b. the first lane, in team.json order, whose area (zone folder and `owns`) matches rel;
      c. the first whose area matches with case folded on both sides (rel is a case-only
         match, refused whatever the lane);
      d. the orchestrator: no lane owns it.
    A walled lane (zone "." with other lanes' areas) is never its own owner: b and c skip it.
    A zoned lane may be named by c (`V2/x` for the lane whose zone is `v2`)."""
    if walls.orchestrator_owned(rel):
        return host.ORCHESTRATOR
    if walls.lane_shared_path(rel):
        return None
    claim = walls._doc_claim(rel)
    if walls.lockfile(rel) or walls.owns_doc(rel):
        return None
    # A walled lane's area is everything but the others' entries at least as long as its own longest
    # matching entry, so in_area alone would let it into a reference doc named for another lane (S-7);
    # a claimed doc goes to the claim's owner.
    if walls.in_area(rel) and not (claim is not None and walls.walled()):
        return None
    if claim is not None:
        kind, who = claim
        if kind == "lane":
            return who
        return next((n for n, r in walls.lanes.items()
                     if isinstance(r, dict) and str(r.get("path", "")).strip("/") == who), host.ORCHESTRATOR)
    skip_self = walls.walled()
    areas = [(n, host._area(r)) for n, r in walls.lanes.items()
             if isinstance(r, dict) and not (skip_self and n == walls.lane)]
    for n, pats in areas:
        if any(host._matches(rel, p) for p in pats):
            return n
    for n, pats in areas:
        if any(host._matches(rel.casefold(), p.casefold()) for p in pats):
            return n
    return host.ORCHESTRATOR
