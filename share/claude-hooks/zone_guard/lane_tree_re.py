import re

from zone_guard.config import LANE, TEAM_ROOT


def lane_tree_re():
    """TEAM_ROOT/wo/<lane>/<name> or TEAM_ROOT/zwt/<lane> (the exact lane name), the folder as group 1."""
    lane = re.escape(LANE)
    return r"(" + re.escape(str(TEAM_ROOT)) + r"/(?:wo/" + lane + r"/[^/]+|zwt/" + lane + r"))(/|$)"
