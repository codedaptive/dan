"""Runtime.panes_by_label: the workspace's labelled panes by label."""


def panes_by_label(self, ws):
    return {p.get("label"): p for p in self.herdr.panes(ws) if p.get("label")}
