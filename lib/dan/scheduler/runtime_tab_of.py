from dan.model.team import Session

from .constants import LEADS_TAB, ORC_TAB, STAFF_TAB


def tab_of(self, s: Session) -> str:
    if s.kind == "lane":
        return s.key
    assistant = self.team.data.assistants.get(s.key, {})
    role = str(assistant.get("role", "")).lower()
    if assistant.get("agent") == "director" or role == "designer":
        return LEADS_TAB
    if s.key == "orc" or role == "backporter":
        return ORC_TAB
    return STAFF_TAB
