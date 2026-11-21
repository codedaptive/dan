"""The rows between the pinned top and bottom: the team column, the focus box and the dock."""
import math

from ._join import _join
from ._more import _more

# Under 120 columns the team window keeps the cursor row and its neighbours however tall the focus box is.
TEAM_RESERVE = 3


def _window(body, cursor_row, room):
    if room >= len(body):
        return body
    if room <= 0:
        return []
    first = max(0, min(cursor_row - room // 2, len(body) - room))
    return body[first:first + room]


def _stack(panels, room=math.inf):
    """Panels in order within room rows. A (rows, gap, keep) panel with gap set gets a blank row above it when
    something precedes it. rows may be a function of the room left after that gap, letting DISK drop detail
    before team rows. A rendered box (keep None) is placed whole or left out; the next panel is still tried.
    An unboxed list (keep = its leading rows, the header) is cut by _more to the room left, and is left out only
    when that room cannot hold its header and the `+n more` line."""
    out = []
    for rows, gap, keep in panels:
        gap = [[]] if gap and out and rows else []
        left = room - len(out) - len(gap)
        rows = rows(left) if callable(rows) else rows
        rows = rows if keep is None else _more(rows, left, keep)
        if rows and len(rows) <= left:
            out += gap + rows
    return out


def _middle(left, focus, dock, cursor_row, room, widths):
    """The rows between the pinned top and bottom. focus(rows) is the focus box within that many rows.
    Two columns: the left window keeps the cursor row and the dock fills from its top. One column with a
    height: reserve up to TEAM_RESERVE rows for teams, allocate focus and dock, then render focus, teams, dock."""
    left_width, right_width = widths
    if left_width != right_width:
        return _join(_window(left, cursor_row, room), _stack([(focus(room), False, None)] + dock, room), left_width, right_width)
    if room == math.inf:
        return left + _stack([(focus(room), False, None)] + dock)
    reserve = min(room, TEAM_RESERVE)
    box = focus(room - reserve)
    rest = _stack(dock, room - reserve - len(box))
    return box + _window(left, cursor_row, room - len(box) - len(rest)) + rest
