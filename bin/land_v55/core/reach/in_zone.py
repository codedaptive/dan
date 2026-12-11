# in_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def in_zone(team, f, zone):
    """Test ownership, including overlapping whole-repo zones, rather than the first matching zone."""
    return touches_zone(team.zones, [f], zone)
