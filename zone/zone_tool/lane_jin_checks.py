"""The session's lane and the ccjin checks its manifest entry lists (lane_jin_checks)."""
from collections.abc import Mapping
import sys

from zone_tool.session_lane import session_lane


def lane_jin_checks(environ: Mapping[str, str]) -> tuple[str, dict[str, list[str]]] | None:
    """(name, jin_checks) of the session's lane (session_lane: owns first, else name), when that `[[lanes]]` entry
    has a `jin_checks` table: its values are check ids, its keys the ccjin levels a run reads (unit, zone,
    validation; the integration group reads level zone, ccjin_level) and integration, which the spec's example also
    lists and only test-status's id list reads here.
    None when there is no manifest, no lane matches, or the lane has no jin_checks table; also None when the lane has
    a jin_checks table but no name, with one stderr line naming its owns, since the name is what the caller reports.
    test-status with no args, commit-record, and ccjin_selector for the lane's zone or the repo root refuse on a
    nameless lane (nameless_lane); this line is their one line of output."""
    lane = session_lane(environ)
    if lane is None or not isinstance(lane.get("jin_checks"), dict):
        return None
    if "name" not in lane:
        print(f"ccjin: lane with owns {':'.join(lane.get('owns') or [])} has jin_checks but no name", file=sys.stderr)
        return None
    return lane["name"], lane["jin_checks"]
