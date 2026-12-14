"""The session's lane and the ccjin checks its manifest entry lists (lane_jin_checks)."""
import sys
from collections.abc import Mapping

from dan.zone.session_lane import session_lane


def lane_jin_checks(environ: Mapping[str, str], *, ports) -> tuple[str, dict[str, list[str]]] | None:
    """(name, jin_checks) of the session's lane (session_lane: owns first, else name), when that `[[lanes]]` entry
    has a `jin_checks` table; on the orc session with no lane match, ("orc", the manifest's top-level
    `orchestrator_jin_checks`), the entry session_lane makes for the orc zone. The table's values are check ids, its
    keys the ccjin levels a run reads (unit, zone, validation, and integration, which the integration group reads when
    it selects no zone check: ccjin_level; test-status's id list reads all four).
    None when there is no manifest, no lane matches (orc with no orchestrator_jin_checks table included), or the lane
    has no jin_checks table; also None when the lane has a jin_checks table but no name, with one stderr line naming
    its owns, since the name is what the caller reports.
    test-status with no args, commit-record, and ccjin_selector for the lane's zone or the repo root refuse on a
    nameless lane (nameless_lane); this line is their one line of output."""
    lane = session_lane(environ, ports=ports)
    if lane is None or not isinstance(lane.get("jin_checks"), dict):
        return None
    if "name" not in lane:
        print(f"ccjin: lane with owns {':'.join(lane.get('owns') or [])} has jin_checks but no name", file=sys.stderr)
        return None
    return lane["name"], lane["jin_checks"]
