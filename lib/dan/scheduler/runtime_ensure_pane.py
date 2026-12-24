from dan.model.team import Session


def ensure_pane(self, s: Session, ws=None):
    ws = ws or self.workspace()
    panes = self.panes_by_label(ws)
    if s.agent in panes:
        return panes[s.agent]["pane_id"]
    legacy = self.legacy_pane(s, panes)
    if legacy is not None:
        return legacy["pane_id"]
    if s.kind == "lane":
        res = self.herdr.tab_create(ws, str(s.cwd), s.key)
        pane = res["root_pane"]["pane_id"]
    else:
        tab, _ = self.tab_id(ws, self.tab_of(s), str(self.team.data.root))
        in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == tab]
        free = [p for p in in_tab if not p.get("label")]
        if free:
            pane = free[0]["pane_id"]
        else:
            anchor = in_tab[-1]["pane_id"]
            pane = self.herdr.pane_split(anchor, "right" if len(in_tab) % 2 else "down", str(s.cwd))["pane"]["pane_id"]
    self.herdr.pane_rename(pane, s.agent)
    return pane
