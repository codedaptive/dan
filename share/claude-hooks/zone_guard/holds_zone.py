import os

from zone_guard.config import ZONE   # before lane_walls: it puts share/ on sys.path
from lane_walls import OWNED_DOC_DIRS                            # the ownership rule, shared with push-up
from zone_guard.repo_rel import repo_rel

_OWNED_DOC_PARENTS = tuple(dict.fromkeys(os.path.dirname(d) for d in OWNED_DOC_DIRS))


def holds_zone(p):
    """A folder that contains the zone or its docs (packages, apps, docs): staging it is fine.
    The docs folders are `docs`, each OWNED_DOC_DIRS folder and their parents (docs/_public,
    docs/internal), so staging a parent behaves the same for every reference folder."""
    rel = repo_rel(p)
    if rel is None:
        return False
    rel = rel.rstrip("/")
    return rel in ("", ".") or ZONE.startswith(rel + "/") or rel in ("docs", *OWNED_DOC_DIRS, *_OWNED_DOC_PARENTS)
