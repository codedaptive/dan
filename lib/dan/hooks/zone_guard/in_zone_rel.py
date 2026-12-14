from dan.hooks.zone_guard.lane_rule import lane_rule


def in_zone_rel(ctx, rel):
    return lane_rule(ctx).in_area(rel)
