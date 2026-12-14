"""Whether a target is a zone that ccjin_selector names by check ids (is_zone_target)."""
from collections.abc import Mapping
from pathlib import Path

from zone_tool.is_repo_root import is_repo_root
from zone_tool.names_lane_path import names_lane_path
from zone_tool.session_lane import session_lane
from zone_tool.configured_manifest import configured_manifest


def is_zone_target(environ: Mapping[str, str], root: Path, target: str) -> bool:
    """Whether target is a zone ccjin_selector names by check ids: the repo root (is_repo_root), or on a named lane
    with jin_checks its own zone (the orc zone's, from session_lane's entry for orc, is the repo root), else any
    manifest lane's `path`. Read without lane_jin_checks, whose stderr line for a nameless lane ccjin_test prints."""
    lane = session_lane(environ)
    owns = lane is not None and isinstance(lane.get("jin_checks"), dict) and "name" in lane
    lanes = [lane] if owns else (configured_manifest(environ) or {}).get("lanes") or []
    return is_repo_root(root, target) or any(names_lane_path(entry.get("path", "."), target) for entry in lanes)
