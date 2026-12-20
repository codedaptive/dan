"""Runtime.tab_of: the tab a session's pane goes in."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session

from .constants import DIRECT_TAB, STAFF_TAB


def tab_of(self, s: Session) -> str:
    if s.kind == "lane":
        return s.key
    assistant = self.team.data.assistants.get(s.key, {})
    if assistant.get("agent") == "director" or str(assistant.get("role", "")).lower() == "designer":
        return DIRECT_TAB
    if s.key == "orc":
        return s.display
    lander = self.team.session(seat_name(self.team.data.manifest or {}, "lander"))
    orc = self.team.session("orc")
    if lander is not None and lander.key == s.key and orc is not None:
        return orc.display
    return STAFF_TAB
