"""The one rule for "what may this lane edit" (REQUEST #834, ruling R-3).

zone-guard.py asks it before every edit. `codeteam push-up` asks it too (walls_refusals in
bin/land_v55/session/doors/, cli lane), by path import (`share/lane_walls.py`), before a push
goes up (ruling R-3), so the hook and the push give one answer.
Pure stdlib. Importing it reads no environment and none of the lane's facts files (team.json, the
zone-docs mapping, the manifest); it loads its own sibling pieces by path. The caller passes the lane's
facts (lane, zone, owns, team.json's lanes, the zone-docs mapping, the manifest's
orchestrator_owns and lane_shared) as arguments, or builds them with load_walls(), which reads the two JSON
files and the manifest TOML it is pointed at, only when called.

Paths are repo-relative, as git records them (`V2/x` is not inside `v2`). Case is never
folded to let a path through; it is folded only to refuse more (see Walls.in_area and
refused_by).
"""
import importlib.util
from pathlib import Path

ORCHESTRATOR = "orchestrator"
LOCKFILES = frozenset({"Cargo.lock", "Package.resolved"})   # change with a zone's own builds, anywhere
# A zone's SPEC, INTERFACE and their public copies live in these folders, named for the zone.
OWNED_DOC_DIRS = ("docs/reference", "docs/_public/reference", "docs/internal/reference")


# The rest lives in sibling files, one symbol each, loaded by path so this file still loads by path with share off
# sys.path (`python -I`). Each piece that needs this module's names reads them through `host`, a live view of this
# namespace; the loader's own names are deleted afterwards, so they are not taken for lane_walls' own.
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
_norm = _loader.codeteam_jj_load_with_host(_here / "lane_walls_norm.py", globals())._norm
_matches = _loader.codeteam_jj_load_with_host(_here / "lane_path_matches.py", globals()).path_matches
_area = _loader.codeteam_jj_load_with_host(_here / "lane_walls_area.py", globals())._area
Walls = _loader.codeteam_jj_load_with_host(_here / "lane_walls_walls.py", globals()).Walls
refused_by = _loader.codeteam_jj_load_with_host(_here / "lane_walls_refused_by.py", globals()).refused_by
load_walls = _loader.codeteam_jj_load_with_host(_here / "lane_walls_load_walls.py", globals()).load_walls
del importlib, _here, _spec, _loader
