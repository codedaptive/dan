"""The session's lane entry when it is nameless: a jin_checks table and no name (nameless_lane)."""
from collections.abc import Mapping

from dan.zone.session_lane import session_lane


def nameless_lane(environ: Mapping[str, str], *, ports) -> dict | None:
    """The session's `[[lanes]]` entry (session_lane) when it has a `jin_checks` table and no `name`, else None.
    lane_jin_checks prints one stderr line naming such a lane's owns and gives None; ccjin_selector (for the lane's zone or
    the repo root), cmd_test_status (no args) and cmd_commit_record ask this to refuse instead of reading None as no
    lane."""
    lane = session_lane(environ, ports=ports)
    if lane is None or not isinstance(lane.get("jin_checks"), dict) or "name" in lane:
        return None
    return lane
