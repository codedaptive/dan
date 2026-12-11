from zone_guard.lane_rule import lane_rule


def in_zone_rel(rel):
    return lane_rule().in_area(rel)
