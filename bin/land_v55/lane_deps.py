from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def lane_deps(team: Team, zone: str) -> list[str]:
    """The zones named in the lane's optional deps list; lanes are named as Team._zones names them."""
    for lane in team.m.get("lanes", []):
        if "glob" not in lane and (lane.get("name") or host.os.path.basename(lane.get("path", ".").strip("/") or ".")) == zone:
            return lane.get("deps", [])
    return []
