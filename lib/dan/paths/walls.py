"""Lane ownership and the generated files allowed across a boundary."""
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from dan.paths.clean_owns import clean_owns
from dan.paths.patterns import generated_matches, lane_area as _area, path_matches as _matches
from dan.paths.refusal import ORCHESTRATOR
from dan.paths.refusal_of import refusal_of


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
    Methods: others, walled, winner, in_area, in_g1_zone (land G1's zone test), owns_doc, lockfile,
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

    def winner(self, rel, prefer=None) -> tuple[str, str] | None:
        """(lane, pattern) of the other lane's longest entry matching rel case-folded that is at least as long
        as this lane's longest matching owns entry (-1 when none), the lane named prefer first on a tie; or None."""
        own = max((len(p) for p in self.owns if _matches(rel, p)), default=-1)
        hits = [(n, p) for n, p in self.others() if len(p) >= own and _matches(rel.casefold(), p.casefold())]
        return max(hits, key=lambda e: (len(e[1]), e[0] == prefer), default=None)

    def in_area(self, rel):
        """True when rel is in this lane's own area. A walled lane's area is everything but
        the other lanes' areas, and a case-only match of one of those is refused too (folding
        also folds glob classes like [A-Z]; harmless, it only refuses more). A whole-repo lane
        with no other lane's area owns the whole repo. A zoned lane's area is its zone folder
        and its `owns`, compared exactly."""
        if self.walled():
            return self.winner(rel) is None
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
    """Return the owner from refusal_of, or None for an allowed path."""
    r = refusal_of(rel, walls)
    return None if r is None else r.owner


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
