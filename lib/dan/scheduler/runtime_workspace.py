def workspace(self):
    for w in self.herdr.workspaces():
        if w.get("label") == self.team.product:
            return w["workspace_id"]
    return None
