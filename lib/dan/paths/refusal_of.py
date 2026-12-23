"""Lane wall decisions in ownership order."""
from typing import TYPE_CHECKING

from dan.paths.patterns import lane_area, path_matches
from dan.paths.refusal import ORCHESTRATOR, Refusal

if TYPE_CHECKING:
    from dan.paths.walls import Walls


def refusal_of(rel: str, walls: "Walls") -> Refusal | None:
    """None when walls.lane may edit rel; else the owner and deciding step.

    The orchestrator owns, ahead of every rule below (own area, own `owns`, own reference docs,
    lockfiles), any path that matches an entry of walls.orchestrator_owns (S-8) the way `owns`
    matches (the folder and what is under it, an exact file, or a glob), or matches one with
    case folded on both sides (Walls.orchestrator_owned). This step, "orchestrator_owns",
    holds for every lane: zoned, walled or whole-repo.

    Next, every lane (zoned, walled or whole-repo) may edit a path that matches an entry of
    walls.lane_shared the same way, case exact (Walls.lane_shared_path), ahead of every rule
    below: so a listed path is let through even when it is a reference doc another lane's name
    claims (S-7) or lies in another lane's area.

    Otherwise allowed: a lockfile anywhere, a path in the lane's area, the lane's own reference docs. A
    walled lane's area does not include a reference doc named for another lane (S-7): that
    goes to the owner, found by rule a below.
    The owner of anything else, first that applies:
      a. "reference doc": the lane whose zone is the one zone_docs names for it (the
         orchestrator when no lane has that zone), else the lane whose zone name it carries;
      b. "longer entry" for a walled lane, else "team order": the first lane, in team.json
         order, whose area (zone folder and `owns`) matches rel;
      c. "case-fold": the first whose area matches with case folded on both sides (rel is a
         case-only match, refused whatever the lane);
      d. "no owner": the orchestrator when no lane owns it.
    A walled lane (zone "." with other lanes' areas) is never its own owner: b and c skip it.
    A zoned lane may be named by c (`V2/x` for the lane whose zone is `v2`)."""
    if walls.orchestrator_owned(rel):
        return Refusal(ORCHESTRATOR, "orchestrator_owns")
    if walls.lane_shared_path(rel):
        return None
    claim = walls._doc_claim(rel)
    if walls.lockfile(rel) or walls.owns_doc(rel):
        return None
    if walls.in_area(rel) and not (claim is not None and walls.walled()):
        return None
    if claim is None:
        return _area_refusal(rel, walls)
    kind, who = claim
    if kind == "lane":
        return Refusal(who, "reference doc")
    owner = next((n for n, r in walls.lanes.items()
                  if isinstance(r, dict) and str(r.get("path", "")).strip("/") == who), ORCHESTRATOR)
    return Refusal(owner, "reference doc")


def _area_refusal(rel: str, walls: "Walls") -> Refusal:
    skip_self = walls.walled()
    areas = [(n, lane_area(r)) for n, r in walls.lanes.items()
             if isinstance(r, dict) and not (skip_self and n == walls.lane)]
    for n, pats in areas:
        if any(path_matches(rel, p) for p in pats):
            return Refusal(n, "longer entry" if skip_self else "team order")
    for n, pats in areas:
        if any(path_matches(rel.casefold(), p.casefold()) for p in pats):
            return Refusal(n, "case-fold")
    return Refusal(ORCHESTRATOR, "no owner")
