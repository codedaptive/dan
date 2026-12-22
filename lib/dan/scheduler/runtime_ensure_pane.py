"""Runtime.ensure_pane: a session's labelled pane, made in its tab when missing."""
from dan.manifest.seats import loop_seat_name
from dan.manifest.tab_of import tab_of
from dan.model.team import Session

from dan.scheduler.orchestrator_display import orchestrator_display


def _rename_legacy_tab(herdr, ws, display):
    tabs = {t.get("label"): t for t in herdr.tabs(ws)}
    if display not in tabs and "orc" in tabs:
        herdr.tab_rename(tabs["orc"]["tab_id"], display)


def ensure_pane(self, s: Session, ws=None):
    ws = ws or self.workspace()
    panes = self.panes_by_label(ws)
    if s.agent in panes:
        return panes[s.agent]["pane_id"]
    display = orchestrator_display(self.team)
    label = tab_of(s, self.team.data.assistants, display, loop_seat_name(self.team.data.manifest, "lander"))
    if s.kind == "lane":
        res = self.herdr.tab_create(ws, str(s.cwd), label)
        pane = res["root_pane"]["pane_id"]
    else:
        if label == display:
            _rename_legacy_tab(self.herdr, ws, display)
        tab, _ = self.tab_id(ws, label, str(self.team.data.root))
        in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == tab]
        free = [p for p in in_tab if not p.get("label")]
        if free:
            pane = free[0]["pane_id"]
        else:
            anchor = in_tab[-1]["pane_id"]
            pane = self.herdr.pane_split(anchor, "right" if len(in_tab) % 2 else "down", str(s.cwd))["pane"]["pane_id"]
    self.herdr.pane_rename(pane, s.agent)
    return pane
