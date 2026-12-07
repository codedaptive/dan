from zone_guard.lane_copy import lane_copy
from zone_guard.protected import protected


def foreign_folder(where: str) -> bool:
    """True for a folder under the protected roots that is not one of this lane's own (lane_copy): where a lane's
    folder-judged jj and ccwuji commands are refused."""
    return protected(where) and not lane_copy(where)
