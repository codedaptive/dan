"""lane_walls_walls: lane_walls' Walls, one lane's facts and the questions asked of them.

lane_walls loads this file by path with `host`, a live view of lane_walls' namespace, and binds Walls on itself; the
methods read lane_walls' names (_matches, _area, _norm, LOCKFILES, OWNED_DOC_DIRS) through host, never by import.
"""
from dataclasses import dataclass
import os
import re
from typing import Mapping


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
                if n != self.lane and isinstance(r, dict) for x in host._area(r)]

    def orchestrator_owned(self, rel):
        """True when rel matches an entry of orchestrator_owns: the folder and what is under it,
        an exact file or a glob, also with case folded on both sides (S-8). It holds for every
        lane, whatever its zone, and reads nothing but this object."""
        return any(host._matches(rel, p) or host._matches(rel.casefold(), p.casefold())
                   for p in self.orchestrator_owns)

    def lockfile(self, rel):
        """True when rel is a lock file (its name is in LOCKFILES) the orchestrator does not own:
        every lane may edit one anywhere, since its own builds change it (R-3). The landing
        tool's wall check asks this too, so a work order may commit the lock its build
        regenerates (D431, D540)."""
        return os.path.basename(rel) in host.LOCKFILES and not self.orchestrator_owned(rel)

    def in_g1_zone(self, rel):
        """True when rel is in the lane's zone as land's G1 builds it (Team._zones) and matches it
        (touches_zone): a "." lane with owns has exactly its owns, a "." lane without owns the whole
        repo, any other lane its zone folder and its owns. Unlike in_area it neither walls off other
        lanes' areas nor asks refused_by."""
        zone, owns = self.zone.strip("/") or ".", [o.strip("/") for o in self.owns]
        dirs = owns if zone == "." and owns else [zone, *owns]
        return any(d in (".", "") or host._matches(rel, d) for d in dirs)

    def lane_shared_path(self, rel):
        """True when rel matches an entry of lane_shared (the folder and what is under it, an exact
        file or a glob), case exact, and the orchestrator does not own it: every lane may edit it.
        The landing tool's wall check can ask this beside lockfile; it reads nothing but this object."""
        return any(host._matches(rel, p) for p in self.lane_shared) and not self.orchestrator_owned(rel)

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
            own = max((len(p) for p in self.owns if host._matches(rel, p)), default=-1)
            return not any(len(pat) >= own and host._matches(rel.casefold(), pat.casefold())
                           for _, pat in self.others())
        if self.zone == ".":
            return True
        return (rel == self.zone or rel.startswith(self.zone + "/")
                or any(host._matches(rel, pat) for pat in self.owns))

    def _stems(self):
        """{stem: lane}: every lane's zone name normalised, with and without a Kit/Lib ending;
        the first lane wins a stem."""
        stems = {}
        for n, r in self.lanes.items():
            if not isinstance(r, dict):
                continue
            base = host._norm(os.path.basename(str(r.get("path", "")).rstrip("/")))
            if base:
                for stem in {base, re.sub(r"(KIT|LIB)$", "", base) or base}:
                    stems.setdefault(stem, n)
        return stems

    def _doc_claim(self, rel):
        """Who a reference doc is named for: ("zone", zone) from zone_docs, ("lane", lane) from
        the longest lane stem, or None (not in a reference folder, or no one's name on it)."""
        d, name = os.path.split(rel)
        if d not in host.OWNED_DOC_DIRS:
            return None
        key = host._norm(name)
        for stem, zone in self.zone_docs.items():
            if not stem.startswith("_") and key.startswith(host._norm(stem)):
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
