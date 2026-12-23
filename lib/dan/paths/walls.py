"""Lane ownership and the generated files allowed across a boundary."""
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from dan.paths.clean_owns import clean_owns
from dan.paths.patterns import generated_matches, lane_area as _area, path_matches as _matches


ORCHESTRATOR = "orchestrator"
LOCKFILES = frozenset({"Cargo.lock", "Package.resolved"})   # change with a zone's own builds, anywhere
# A zone's SPEC, INTERFACE and their public copies live in these folders, named for the zone.
OWNED_DOC_DIRS = ("docs/reference", "docs/_public/reference", "docs/internal/reference")


def _norm(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())


@dataclass(frozen=True)
class Walls:
    """One lane's facts. `lanes` is team.json's "lanes" as is (an entry may lack "owns" or
    "path"; one that is not a dict is skipped); `zone_docs` is zone-docs.json (keys starting
    "_" are comments); `orchestrator_owns` is the manifest's top-level list of paths the
    orchestrator owns on every lane (S-8), matched as `owns` is; `lane_shared` is the manifest's
    top-level list of paths any lane may edit, matched as `owns` is; both empty by default.
    Methods: others, walled, in_area, in_g1_zone (land G1's zone test), owns_doc, lockfile,
    orchestrator_owned (is a path one the orchestrator owns), which refused_by asks first, and
    lane_shared_path (is a path any lane may edit), which it asks next."""
    lane: str
    zone: str
    owns: tuple[str, ...]
    lanes: Mapping[str, Mapping]
    zone_docs: Mapping[str, str]
    orchestrator_owns: tuple[str, ...] = ()
    lane_shared: tuple[str, ...] = ()

    def others(self):
        """[(lane, path or glob)] that the other lanes own: their zone folder and their `owns`."""
        return [(n, x) for n, r in self.lanes.items()
                if n != self.lane and isinstance(r, dict) for x in _area(r)]

    def orchestrator_owned(self, rel):
        """True when rel matches an entry of orchestrator_owns: the folder and what is under it,
        an exact file or a glob, also with case folded on both sides (S-8). It holds for every
        lane, whatever its zone, and reads nothing but this object."""
        return any(_matches(rel, p) or _matches(rel.casefold(), p.casefold())
                   for p in self.orchestrator_owns)

    def lockfile(self, rel):
        """True when rel is a lock file (its name is in LOCKFILES) the orchestrator does not own:
        every lane may edit one anywhere, since its own builds change it (R-3). The landing
        tool's wall check asks this too, so a work order may commit the lock its build
        regenerates (D431, D540)."""
        return os.path.basename(rel) in LOCKFILES and not self.orchestrator_owned(rel)

    def in_g1_zone(self, rel):
        """True when rel is in the lane's zone as land's G1 builds it (Team._zones) and matches it
        (touches_zone): a "." lane with owns has exactly its owns, a "." lane without owns the whole
        repo, any other lane its zone folder and its owns. Unlike in_area it neither walls off other
        lanes' areas nor asks refused_by."""
        zone, owns = self.zone.strip("/") or ".", list(clean_owns(self.owns))
        dirs = owns if zone == "." and owns else [zone, *owns]
        return any(d in (".", "") or _matches(rel, d) for d in dirs)

    def lane_shared_path(self, rel):
        """True when rel matches an entry of lane_shared (the folder and what is under it, an exact
        file or a glob), case exact, and the orchestrator does not own it: every lane may edit it.
        The landing tool's wall check can ask this beside lockfile; it reads nothing but this object."""
        return any(_matches(rel, p) for p in self.lane_shared) and not self.orchestrator_owned(rel)

    def walled(self):
        """A whole-repo lane (zone ".") on a team where other lanes own folders: it edits
        anything but those."""
        return self.zone == "." and bool(self.others())

    def in_area(self, rel):
        """True when rel is in this lane's own area. A walled lane's area is everything but
        the other lanes' areas, and a case-only match of one of those is refused too (folding
        also folds glob classes like [A-Z]; harmless, it only refuses more). A whole-repo lane
        with no other lane's area owns the whole repo. A zoned lane's area is its zone folder
        and its `owns`, compared exactly."""
        if self.walled():
            # The longest owned entry holding rel wins (as path_owner and longest_owners judge): another lane's
            # folder entry ("tests") does not take a file this lane lists by a longer entry
            # ("tests/test_x.py"), existing or new (creator 12-09, aimodel #29373, #28025).
            own = max((len(p) for p in self.owns if _matches(rel, p)), default=-1)
            return not any(len(pat) >= own and _matches(rel.casefold(), pat.casefold())
                           for _, pat in self.others())
        if self.zone == ".":
            return True
        return (rel == self.zone or rel.startswith(self.zone + "/")
                or any(_matches(rel, pat) for pat in self.owns))

    def _stems(self):
        """{stem: lane}: every lane's zone name normalised, with and without a Kit/Lib ending;
        the first lane wins a stem."""
        stems = {}
        for n, r in self.lanes.items():
            if not isinstance(r, dict):
                continue
            base = _norm(os.path.basename(str(r.get("path", "")).rstrip("/")))
            if base:
                for stem in {base, re.sub(r"(KIT|LIB)$", "", base) or base}:
                    stems.setdefault(stem, n)
        return stems

    def _doc_claim(self, rel):
        """Who a reference doc is named for: ("zone", zone) from zone_docs, ("lane", lane) from
        the longest lane stem, or None (not in a reference folder, or no one's name on it)."""
        d, name = os.path.split(rel)
        if d not in OWNED_DOC_DIRS:
            return None
        key = _norm(name)
        for stem, zone in self.zone_docs.items():
            if not stem.startswith("_") and key.startswith(_norm(stem)):
                return ("zone", zone.strip("/"))
        stems = self._stems()
        best = max((s for s in stems if key.startswith(s)), key=len, default=None)
        return None if best is None else ("lane", stems[best])

    def owns_doc(self, rel):
        """True for <ZONE>_*.md in docs/reference, docs/_public/reference or docs/internal/reference: the file goes to the lane
        whose zone name is the longest match (MOOTX01_APP_* to Mootx01-App, not mootx01).
        zone_docs is read first: a stem it lists (for a name that is not a lane's folder name)
        goes to the zone it names, ahead of the lane-name match."""
        claim = self._doc_claim(rel)
        if claim is None:
            return False
        kind, who = claim
        return who == (self.zone if kind == "zone" else self.lane)


def refused_by(rel: str, walls: Walls) -> str | None:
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
        return ORCHESTRATOR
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
                     if isinstance(r, dict) and str(r.get("path", "")).strip("/") == who), ORCHESTRATOR)
    skip_self = walls.walled()
    areas = [(n, _area(r)) for n, r in walls.lanes.items()
             if isinstance(r, dict) and not (skip_self and n == walls.lane)]
    for n, pats in areas:
        if any(_matches(rel, p) for p in pats):
            return n
    for n, pats in areas:
        if any(_matches(rel.casefold(), p.casefold()) for p in pats):
            return n
    return ORCHESTRATOR


def generated_crossing(changed: Iterable[str], walls: Walls,
                       generated: Mapping[str, tuple[str, ...]]) -> tuple[list[str], list[str]]:
    """(allowed, not_allowed): the changed paths outside walls, in the order given; inside paths are in neither."""
    paths = list(changed)
    allowed, not_allowed = [], []
    for path in paths:
        if refused_by(path, walls) is None:
            continue
        crosses = any(generated_matches(path, gen)
                      and any(generated_matches(o, inp) for inp in inputs for o in paths if o != path)
                      for gen, inputs in generated.items())
        (allowed if crosses else not_allowed).append(path)
    return allowed, not_allowed
