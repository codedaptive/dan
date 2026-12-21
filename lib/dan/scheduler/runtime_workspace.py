"""Runtime.workspace: the team's herdr workspace."""
from dan.model.errors import HerdrError


def workspace(self, create: bool = True) -> str | None:
    ws = next((w["workspace_id"] for w in self.herdr.workspaces() if w.get("label") == self.team.product), None)
    if not create:
        return ws
    if ws is None:
        ws = self.herdr.workspace_create(str(self.team.data.root), self.team.product)["workspace"]["workspace_id"]
    if getattr(self, "_first_tab_checked", False):
        return ws
    orc = self.team.session("orc")
    if orc is None:
        return ws
    name = self.tab_of(orc)
    try:
        tabs = self.herdr.tabs(ws)
        if tabs and tabs[0].get("label") != name:
            self.herdr.tab_rename(tabs[0]["tab_id"], name)
    except HerdrError:
        return ws
    self._first_tab_checked = True
    return ws
