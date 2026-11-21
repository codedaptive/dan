"""The deck screen as rows of (text, colour word) segments."""
import math

from ._agents import _agents
from ._alerts import _alerts
from ._build_box import _build_box
from ._clip import _clip
from ._dicts import _dicts
from ._disk import _disk
from ._fleet import _fleet
from ._focus import _focus
from ._header import _header
from ._keys import _keys
from ._left import _left
from ._mapping import _mapping
from ._messages import _messages
from ._middle import _middle
from ._num import _num
from ._pinned import _pinned
from ._teams import _teams
from .visible import visible

Row = list[tuple[str, str | None]]


def render(snap: dict, width: int, *, cursor=0, expanded=None, all_agents=False, team_filter=None,
           alert_log=None, height=None, motion=False, flash=None) -> list[Row]:
    """Boxed canvas, at most width columns. At a fixed height, pin fleet and alerts around the middle and fill
    it as _middle says. Without a height, one-column screens show the whole team stack followed by focus and
    the remaining dock panels. motion adds the `~` tags; flash, a set of (team, message id), lights those log
    lines and their recipients' rows, and only with motion."""
    snap = snap or {}
    width = max(0, width)
    flash = flash if motion else None
    now = _num(snap.get("at")) or 0
    teams, vis = _teams(snap, team_filter), visible(snap, team_filter)
    cursor = max(0, min(cursor, len(vis) - 1))
    sid, team, session = vis[cursor] if vis else (None, None, None)
    is_expanded = sid is not None and sid in (expanded or ())
    alerts = _dicts(snap.get("alerts") if alert_log is None else alert_log)
    header, fleet, keys = _header(snap, teams, alerts, width, team_filter), _fleet(teams, snap, width, motion), _keys(width)
    # A 53-column dock plus one separator leaves 66 columns for teams at width 120;
    # wider screens give the additional space to the team boxes.
    left_width, right_width = (width - 54, 53) if width >= 120 else (width, width)
    left = _left(teams, team, session, now, left_width, width >= 180, motion, flash, snap.get("savings"))

    def focus(room):
        return _focus(session, team, now, right_width, is_expanded, room, motion) if session is not None else []

    # The agents list cuts below its header; BUILDS and log stay whole or absent. DISK fits the room left,
    # dropping whole worktrees and largest rows before omitting the box if its team rows and borders cannot fit.
    dock = [(_agents(vis, now, cursor, all_agents, right_width, is_expanded, motion), True, 1),
            (_build_box(_mapping(snap.get("builds")), right_width, motion), True, None),
            (_messages(team, right_width, flash) if team is not None else [], False, None),
            (lambda room: _disk(teams, snap, now, right_width, room, motion), False, None)]
    if height is not None:
        top, bottom, key_rows = _pinned(header, fleet, alerts, keys, max(0, height), width)
        room = max(0, height - len(top) - len(bottom) - len(key_rows))
    else:
        top, bottom, key_rows, room = header + fleet, _alerts(alerts, width), [keys], math.inf
    cursor_row = next((i for i, row in enumerate(left) if any("▸" in text for text, _ in row)), 0)
    middle = _middle(left, focus, dock, cursor_row, room, (left_width, right_width))
    return [_clip(row, width) for row in top + middle + bottom + key_rows]
