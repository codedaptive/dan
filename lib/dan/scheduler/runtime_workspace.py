"""Runtime.workspace: name a new workspace's first tab after the orchestrator's display name."""
from dan.scheduler.orchestrator_display import orchestrator_display


def workspace(self, create=True):
    for w in self.herdr.workspaces():
        if w.get("label") == self.team.product:
            return w["workspace_id"]
    if not create:
        return None
    res = self.herdr.workspace_create(str(self.team.data.root), self.team.product)
    self.herdr.tab_rename(res["tab"]["tab_id"], orchestrator_display(self.team))
    return res["workspace"]["workspace_id"]
