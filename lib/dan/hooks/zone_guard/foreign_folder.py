from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.protected import protected


def foreign_folder(ctx, where: str) -> bool:
    """True for a folder under the protected roots that is not one of this lane's own (lane_copy): where a lane's
    folder-judged ccwuji commands are refused."""
    return protected(ctx, where) and not lane_copy(ctx, where)
