from zone_guard.config import ZONE
from zone_guard.lane_rule import lane_rule
from zone_guard.lane_session import lane_session


def walls():
    """A whole-repo lane (zone ".") on a team where other lanes own folders (bench's
    benchmarking beside harness): it may run and build anything, and edits anything but
    another lane's folders (Bob 2026-10-24). A path that matches another lane's folder
    only in case (`V2/x` for `v2`) is refused too."""
    return ZONE == "." and lane_session() and lane_rule().walled()
