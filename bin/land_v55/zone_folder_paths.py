from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_folder_paths(team: Team, zone: str) -> list[str]:
    """A zone folder's sparse paths: the whole tree (".") for orc; otherwise the zone's own, its deps' and the root
    files, with glob patterns expanded."""
    if zone == "orc":
        return ["."]
    patterns = [*team.zones[zone], *(p for dep in host.lane_deps(team, zone) for p in team.zones.get(dep, [])),
                *team.c("root_files", [])]
    # A pattern that matches nothing is dropped: jj's sparse set takes paths, not patterns.
    paths = [match for p in patterns
             for match in (sorted(host.glob.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p])]
    paths = list(dict.fromkeys(paths))
    if not paths:
        host.die(f"zone {zone} has no paths for its folder: its owns, deps and root_files match nothing")
    return paths
