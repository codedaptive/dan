"""The `milestones` box around milestones_panel_rows."""
from ..milestones_panel_rows import milestones_panel_rows
from ._box import _box
from ._c import _c
from ._pad import _pad


def _milestones(teams, width):
    rows = milestones_panel_rows(teams, width - 4)
    return _box(_c("milestones", "dim bold"), [_pad(r, width - 4) for r in rows], width) if rows else []
