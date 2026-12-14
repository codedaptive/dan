import re


def lane_tree_re(ctx):
    """TEAM_ROOT/wo/<lane>/<name> or TEAM_ROOT/zwt/<lane> (the exact lane name), the folder as group 1."""
    lane = re.escape(ctx.LANE)
    return r"(" + re.escape(str(ctx.TEAM_ROOT)) + r"/(?:wo/" + lane + r"/[^/]+|zwt/" + lane + r"))(/|$)"
