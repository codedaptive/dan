"""The ccjin words that select a target's checks at a ccjin level (ccjin_selector)."""
from collections.abc import Mapping
from pathlib import Path

from zone_tool.folder_zone_checks import folder_zone_checks
from zone_tool.is_repo_root import is_repo_root
from zone_tool.lane_jin_checks import lane_jin_checks
from zone_tool.nameless_lane import nameless_lane
from zone_tool.no_checks_line import no_checks_line
from zone_tool.names_lane_path import names_lane_path
from zone_tool.configured_manifest import configured_manifest


def _is_zone(root: Path, target: str, path: str) -> bool:
    """Whether target names the lane's zone (its manifest `path`) or the repo root (is_repo_root)."""
    return names_lane_path(path, target) or is_repo_root(root, target)


def ccjin_selector(environ: Mapping[str, str], root: Path, target: str, level: str) -> list[str] | None:
    """The ccjin words for target at level. On a lane whose manifest entry lists jin_checks (lane_jin_checks), with
    target that lane's zone (its `path`, default ".") or the repo root (`.`, `./`, root's absolute path or a ~ form
    of it, a leading ~ read as HOME), the lane's check ids for level in listed order; a lane listing none for level
    prints one line saying so (no_checks_line) and gives None. The orc zone (lane_jin_checks's "orc", listing the
    manifest's orchestrator_jin_checks) has no `[[lanes]]` entry, so its zone is the repo root. On a nameless lane
    (nameless_lane: jin_checks but no name) with target its zone or the repo root, None with no further line:
    lane_jin_checks's stderr line naming its owns is the one.
    Otherwise (a lane without jin_checks, or no lane), a target that is the repo root or a manifest lane's `path` is
    a folder zone, named by the ids of its own checks at level (folder_zone_checks), never by path: ccjin selects by
    cover, which takes in other zones' checks; [] when it declares none at level. Anything else (a folder that is no
    zone, or a file, or on an owns lane a target other than its zone) is [target], so ccjin selects by path."""
    found = lane_jin_checks(environ)
    lanes = (configured_manifest(environ) or {}).get("lanes") or []
    if found is None:
        nameless = nameless_lane(environ)
        if nameless and _is_zone(root, target, nameless.get("path", ".")):
            return None
        path = "." if is_repo_root(root, target) else next(
            (entry.get("path", ".") for entry in lanes if names_lane_path(entry.get("path", "."), target)), None)
        return [target] if path is None else folder_zone_checks(root, path, level, lanes)
    name, checks = found
    if not _is_zone(root, target, next((entry.get("path", ".") for entry in lanes if entry.get("name") == name), ".")):
        return [target]
    ids = checks.get(level)
    if not ids:
        print(no_checks_line(name, level), flush=True)
        return None
    return list(ids)
