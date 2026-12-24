from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.team.agent_name import agent_name_legacy


def legacy_pane(self, s: Session, panes: dict[str, dict]) -> dict | None:
    old = agent_name_legacy(self.team.product, s.key)
    if old == s.agent or old not in panes or any(old == seat.agent for seat in self.team.sessions()):
        return None
    pane = panes[old]
    for rename in (self.herdr.pane_rename, self.herdr.agent_rename):
        try:
            rename(pane["pane_id"], s.agent)
        except HerdrError as e:
            self.log(f"rename {s.key}: {e}")
    return pane
