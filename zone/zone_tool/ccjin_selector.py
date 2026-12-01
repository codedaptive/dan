"""The ccjin words that select a target's checks at a ccjin level (ccjin_selector)."""
from collections.abc import Mapping
import os
from pathlib import Path

from zone_tool.is_repo_root import is_repo_root
from zone_tool.lane_jin_checks import lane_jin_checks
from zone_tool.team_manifest import team_manifest


def _zone_path(path: str) -> str:
    return os.path.normpath(path.strip("/"))


def ccjin_selector(environ: Mapping[str, str], root: Path, target: str, level: str) -> list[str] | None:
    """The ccjin words for target at level. On a lane whose manifest entry lists jin_checks (lane_jin_checks), with
    target that lane's zone (its `path`, default ".") or the repo root (`.`, `./`, root's absolute path or a ~ form
    of it, a leading ~ read as HOME), the lane's check ids for level in listed order; a lane listing none for level
    prints one line saying so and gives None. Anything else (a lane without jin_checks, no lane, or another target:
    a folder under the root that is not the lane's zone, or a file) is [target], so ccjin selects by path as it does
    without jin_checks."""
    found = lane_jin_checks(environ)
    if found is None:
        return [target]
    name, checks = found
    lanes = (team_manifest(environ) or {}).get("lanes") or []
    path = next(entry.get("path", ".") for entry in lanes if entry.get("name") == name)
    if _zone_path(target) != _zone_path(path) and not is_repo_root(root, target):
        return [target]
    ids = checks.get(level)
    if not ids:
        print(f"ccjin: lane {name} lists no {level} checks (jin_checks.{level})", flush=True)
        return None
    return list(ids)
