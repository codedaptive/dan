"""The left column: team boxes (two across when wide), then the halted, milestones and savings boxes."""
from ..savings_panel_rows import savings_panel_rows
from ._box import _box
from ._c import _c
from ._halted import _halted
from ._join import _join
from ._milestones import _milestones
from ._pad import _pad
from ._team_box import _team_box


def _left(teams, current_team, current, now, width, two_across, motion, flash, savings=None):
    order = [t for t in teams if t.get("state") != "HALTED" and (t.get("state") == "up" or t.get("sessions"))]
    order.sort(key=lambda t: t is not current_team)
    box_width = (width - 1) // 2 if two_across else width
    boxes = [_team_box(t, now, current, box_width, motion, flash) for t in order]
    rows = []
    if two_across:
        columns = [[], []]
        for box in boxes:
            columns[0 if len(columns[0]) <= len(columns[1]) else 1] += box
        rows = _join(columns[0], columns[1], box_width, box_width)
    else:
        rows = sum(boxes, [])
    rows += _halted(teams, width)
    rows += _milestones(teams, width)
    saved = savings_panel_rows(savings, width - 4)
    rows += _box(_c("tokens saved (upper bound)", "dim bold"), [_pad(r, width - 4) for r in saved], width) if saved else []
    return rows
