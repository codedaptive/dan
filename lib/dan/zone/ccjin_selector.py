"""The ccjin words that select a target's checks at a ccjin level (ccjin_selector)."""
from collections.abc import Mapping
from pathlib import Path

from dan.zone.configured_manifest import configured_manifest
from dan.zone.folder_zone_checks import folder_zone_checks
from dan.zone.is_repo_root import is_repo_root
from dan.zone.lane_jin_checks import lane_jin_checks
from dan.zone.nameless_lane import nameless_lane
from dan.zone.names_lane_path import names_lane_path
from dan.zone.no_checks_line import no_checks_line


def _is_zone(root: Path, target: str, path: str, *, ports) -> bool:
    """Whether target names the lane's zone (its manifest `path`) or the repo root (is_repo_root)."""
    return names_lane_path(path, target) or is_repo_root(root, target, ports=ports)


def ccjin_selector(environ: Mapping[str, str], root: Path, target: str, level: str, *, ports) -> list[str] | None:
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
    found = lane_jin_checks(environ, ports=ports)
    lanes = (configured_manifest(environ, ports=ports) or {}).get("lanes") or []
    if found is None:
        nameless = nameless_lane(environ, ports=ports)
        if nameless and _is_zone(root, target, nameless.get("path", "."), ports=ports):
            return None
        path = "." if is_repo_root(root, target, ports=ports) else next(
            (entry.get("path", ".") for entry in lanes if names_lane_path(entry.get("path", "."), target)), None)
        return [target] if path is None else folder_zone_checks(root, path, level, lanes, ports=ports)
    name, checks = found
    if not _is_zone(root, target, next((entry.get("path", ".") for entry in lanes if entry.get("name") == name), "."), ports=ports):
        return [target]
    ids = checks.get(level)
    if not ids:
        print(no_checks_line(name, level), flush=True)
        return None
    return list(ids)
