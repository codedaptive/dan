"""The one rule for "what may this lane edit" (REQUEST #834, ruling R-3).

zone-guard.py asks it before every edit. `codeteam push-up` asks it too (walls_refusals in
bin/land_v55/session/doors/, cli lane), by path import (`share/lane_walls.py`), before a push
goes up (ruling R-3), so the hook and the push give one answer.
Pure stdlib. Importing it reads no environment and none of the lane's facts files (team.json, the
zone-docs mapping, the manifest); the ownership rule lives in dan.paths.walls. The caller passes the lane's
facts (lane, zone, owns, team.json's lanes, the zone-docs mapping, the manifest's
orchestrator_owns and lane_shared) as arguments, or builds them with load_walls(), which reads the two JSON
files and the manifest TOML it is pointed at, only when called.

Paths are repo-relative, as git records them (`V2/x` is not inside `v2`). Case is never
folded to let a path through; it is folded only to refuse more (see Walls.in_area and
refused_by).
"""
import sys
from pathlib import Path

_lib = str(Path(__file__).resolve().parents[1] / "lib")
if _lib not in sys.path:
    sys.path.insert(0, _lib)
del sys, _lib

from dan.paths.walls import ORCHESTRATOR, OWNED_DOC_DIRS, LOCKFILES, Walls, refused_by, _norm, _area, _matches
from dan.hooks.zone_guard.ownership import load_walls as _load
from dan.manifest import reader
import os
from functools import partial


def _read_manifest(path):
    return reader.loads(Path(path).read_bytes())


load_walls = partial(_load, read_text=Path.read_text, read_manifest=_read_manifest, expand=os.path.expanduser)
