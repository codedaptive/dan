"""The ccjin words that select a target's checks at a ccjin level (ccjin_selector)."""
from collections.abc import Mapping
import os
from pathlib import Path

from zone_tool.is_repo_root import is_repo_root
from zone_tool.lane_jin_checks import lane_jin_checks
from zone_tool.nameless_lane import nameless_lane
from zone_tool.team_manifest import team_manifest


def _is_zone(root: Path, target: str, path: str) -> bool:
    """Whether target names the lane's zone (its manifest `path`) or the repo root (is_repo_root)."""
    return os.path.normpath(target.strip("/")) == os.path.normpath(path.strip("/")) or is_repo_root(root, target)


def ccjin_selector(environ: Mapping[str, str], root: Path, target: str, level: str) -> list[str] | None:
    """The ccjin words for target at level. On a lane whose manifest entry lists jin_checks (lane_jin_checks), with
    target that lane's zone (its `path`, default ".") or the repo root (`.`, `./`, root's absolute path or a ~ form
    of it, a leading ~ read as HOME), the lane's check ids for level in listed order; a lane listing none for level
    prints one line saying so and gives None. On a nameless lane (nameless_lane: jin_checks but no name) with target
    its zone or the repo root, None with no further line: lane_jin_checks's stderr line naming its owns is the one.
    Anything else (a lane without jin_checks, no lane, or another target: a folder under the root that is not the
    lane's zone, or a file) is [target], so ccjin selects by path as it does without jin_checks."""
    found = lane_jin_checks(environ)
    if found is None:
        nameless = nameless_lane(environ)
        return None if nameless and _is_zone(root, target, nameless.get("path", ".")) else [target]
    name, checks = found
    lanes = (team_manifest(environ) or {}).get("lanes") or []
    if not _is_zone(root, target, next(entry.get("path", ".") for entry in lanes if entry.get("name") == name)):
        return [target]
    ids = checks.get(level)
    if not ids:
        print(f"ccjin: lane {name} lists no {level} checks (jin_checks.{level})", flush=True)
        return None
    return list(ids)
