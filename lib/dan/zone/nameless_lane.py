import sys

from dan.paths.env_name import env_name
from dan.zone.configured_manifest import configured_manifest


def nameless_lane(*, ports) -> bool:
    lanes = (configured_manifest(ports.env, ports=ports) or {}).get("lanes")
    if not isinstance(lanes, list):
        return False
    session_owns = ports.env.get(env_name("CODETEAM_OWNS"))
    for lane in lanes:
        if not isinstance(lane, dict):
            continue
        owns = ":".join(lane.get("owns", []))
        if owns == session_owns and "jin_checks" in lane and "name" not in lane:
            print(f"ccjin: lane with owns {owns} has jin_checks but no name", file=sys.stderr)
            return True
    return False
