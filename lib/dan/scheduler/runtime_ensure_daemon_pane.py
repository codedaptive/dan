from .constants import TEAM_TAB


def ensure_daemon_pane(self, ws=None):
    ws = ws or self.workspace()
    label = f"{self.team.product}-codeteam2"
    panes = self.panes_by_label(ws)
    if label in panes:
        return panes[label]["pane_id"], False
    tab, _ = self.tab_id(ws, TEAM_TAB, str(self.team.data.root))
    in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == tab]
    free = [p for p in in_tab if not p.get("label")]
    if free:
        pane = free[0]["pane_id"]
    else:
        pane = self.herdr.pane_split(in_tab[-1]["pane_id"], "down", str(self.team.data.root))["pane"]["pane_id"]
    self.herdr.pane_rename(pane, label)
    return pane, True
