"""Runtime's herdr layout: the team's workspace, its tabs and each session's pane."""
from ..team import Session


LEAD_TAB = "orc"             # the orchestrator and designers' tab
STAFF_TAB = "staff"          # the other standing sessions and the loop


def workspace(self, create=True):
    for w in self.herdr.workspaces():
        if w.get("label") == self.team.product:
            return w["workspace_id"]
    if not create:
        return None
    res = self.herdr.workspace_create(str(self.team.t.root), self.team.product)
    self.herdr.tab_rename(res["tab"]["tab_id"], LEAD_TAB)
    return res["workspace"]["workspace_id"]


def tab_of(self, s: Session):
    """Where a session's pane goes: the orchestrator and designers together in the `orc` tab (the
    sessions Bob talks to), every other staff session in `staff` with the loop, a lane in its own tab
    (Bob, 2026-10-27)."""
    if s.kind == "lane":
        return s.key
    a = self.team.t.assistants.get(s.key, {})
    return LEAD_TAB if s.key == "orc" or str(a.get("role", "")).lower() == "designer" else STAFF_TAB


def tab_id(self, ws, label, cwd):
    tabs = {t.get("label"): t for t in self.herdr.tabs(ws)}
    if label in tabs:
        return tabs[label]["tab_id"], None
    res = self.herdr.tab_create(ws, cwd, label)
    return res["tab"]["tab_id"], res["root_pane"]["pane_id"]


def panes_by_label(self, ws):
    return {p.get("label"): p for p in self.herdr.panes(ws) if p.get("label")}


def ensure_pane(self, s: Session, ws=None):
    ws = ws or self.workspace()
    panes = self.panes_by_label(ws)
    if s.agent in panes:
        return panes[s.agent]["pane_id"]
    if s.kind == "lane":
        res = self.herdr.tab_create(ws, str(s.cwd), s.key)
        pane = res["root_pane"]["pane_id"]
    else:
        tab, _ = self.tab_id(ws, self.tab_of(s), str(self.team.t.root))
        in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == tab]
        free = [p for p in in_tab if not p.get("label")]
        if free:
            pane = free[0]["pane_id"]
        else:
            anchor = in_tab[-1]["pane_id"]
            pane = self.herdr.pane_split(anchor, "right" if len(in_tab) % 2 else "down", str(s.cwd))["pane"]["pane_id"]
    self.herdr.pane_rename(pane, s.agent)
    return pane


def ensure_daemon_pane(self, ws=None):
    """The loop runs in a pane of the staff tab, so it is visible next to the sessions it runs."""
    ws = ws or self.workspace()
    label = f"{self.team.product}-codeteam2"
    panes = self.panes_by_label(ws)
    if label in panes:
        return panes[label]["pane_id"], False
    tab, root = self.tab_id(ws, STAFF_TAB, str(self.team.t.root))
    in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == tab]
    free = [p for p in in_tab if not p.get("label")]
    if free:
        pane = free[0]["pane_id"]
    else:
        pane = self.herdr.pane_split(in_tab[-1]["pane_id"], "down", str(self.team.t.root))["pane"]["pane_id"]
    self.herdr.pane_rename(pane, label)
    return pane, True
