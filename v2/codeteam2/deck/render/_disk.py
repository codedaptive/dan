"""DISK: the volume's free space, in a box of its own when the room left holds it."""
import math

from ._box import _box
from ._c import _c
from ._free import _free


def _disk(snap, width, room=math.inf):
    """The DISK box with one body row, the free space; [] when its three rows do not fit the room."""
    if room < 3:
        return []
    return _box(_c("DISK", "blue bold"), [_free(snap)], width)
