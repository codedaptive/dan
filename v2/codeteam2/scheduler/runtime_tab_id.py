"""Runtime.tab_id: a tab of the workspace by label, made when missing."""


def tab_id(self, ws, label, cwd):
    tabs = {t.get("label"): t for t in self.herdr.tabs(ws)}
    if label in tabs:
        return tabs[label]["tab_id"], None
    res = self.herdr.tab_create(ws, cwd, label)
    return res["tab"]["tab_id"], res["root_pane"]["pane_id"]
