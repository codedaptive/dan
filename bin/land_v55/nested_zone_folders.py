from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def nested_zone_folders(team: Team, path: str) -> list[str]:
    """The other zones' folders a folder zone at path leaves out, sorted: every lane's path other than "." and every
    folder (relative to team.repo) a glob lane's glob matches, less path itself. A folder outside path is listed too;
    it holds nothing under path, so leaving it out changes nothing."""
    lanes = team.m.get("lanes", [])
    paths = {(lane.get("path") or "").strip("/") or "." for lane in lanes if "glob" not in lane}
    globbed = {host.os.path.relpath(p, team.repo) for lane in lanes if "glob" in lane
               for p in host.glob.glob(str(team.repo / lane["glob"])) if host.os.path.isdir(p)}
    return sorted((paths | globbed) - {".", path})
