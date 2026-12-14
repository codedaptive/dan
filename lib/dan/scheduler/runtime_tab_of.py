"""Runtime.tab_of: the tab a session's pane goes in."""
from dan.model.team import Session

from .constants import LEAD_TAB, STAFF_TAB


def tab_of(self, s: Session):
    """Where a session's pane goes: the orchestrator and designers together in the `orc` tab (the
    sessions Bob talks to), every other staff session in `staff` with the loop, a lane in its own tab
    (Bob, 2026-10-27)."""
    if s.kind == "lane":
        return s.key
    a = self.team.data.assistants.get(s.key, {})
    return LEAD_TAB if s.key == "orc" or str(a.get("role", "")).lower() == "designer" else STAFF_TAB
