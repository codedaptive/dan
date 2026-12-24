from dan.model.errors import HerdrError

from .constants import TEAM_TAB


def regroup(self) -> None:
    if self.workspace(create=False) is None:
        return
    ws = self.workspace()
    targets = {s.agent: self.tab_of(s) for s in self.team.sessions() if s.kind != "lane"}
    targets[f"{self.team.product}-codeteam2"] = TEAM_TAB
    labels = {t["tab_id"]: t.get("label") for t in self.herdr.tabs(ws)}
    for label, pane in self.panes_by_label(ws).items():
        target = targets.get(label)
        if target is None or labels.get(pane["tab_id"]) == target:
            continue
        try:
            tab, root = self.tab_id(ws, target, str(self.team.data.root))
            try:
                self.herdr.pane_move(pane["pane_id"], tab)
            finally:
                if root is not None:
                    self.herdr.pane_close(root)
        except HerdrError as e:
            self.log(f"regroup: {label}: {e}")
