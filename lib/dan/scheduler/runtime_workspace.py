"""Runtime.workspace: the team's herdr workspace, made with its `orc` tab when missing."""
from .constants import LEAD_TAB


def workspace(self, create=True):
    for w in self.herdr.workspaces():
        if w.get("label") == self.team.product:
            return w["workspace_id"]
    if not create:
        return None
    res = self.herdr.workspace_create(str(self.team.data.root), self.team.product)
    self.herdr.tab_rename(res["tab"]["tab_id"], LEAD_TAB)
    return res["workspace"]["workspace_id"]
