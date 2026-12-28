"""Runtime.name_tabs: name the team's space and each tab in use in the herdr app, each until the app accepts it."""
from __future__ import annotations

from collections.abc import Iterable

from dan.manifest.tab_label import tab_label
from dan.model.herdr_app_error import HerdrAppError


def name_tabs(self, tabs: Iterable[str]) -> None:
    """A missing app or a refused naming is one log line, never an error: the view does not gate a seat."""
    tabs = list(dict.fromkeys(tabs))
    if not tabs:
        return
    team = self.team.product
    if self.herdr_app_found is None:
        self.herdr_app_found = self.herdr_app.available()
        if not self.herdr_app_found:
            self.log(f"{team}: no herdr app; its space and tabs are not named")
    if not self.herdr_app_found:
        return
    try:
        if not self.space_named:
            self.herdr_app.name_space(team, team)
            self.space_named = True
        for tab in tabs:
            if tab not in self.named_tabs:
                self.herdr_app.name_tab(team, tab_label(team, tab), tab)
                self.named_tabs.add(tab)
    except HerdrAppError as e:
        self.log(f"{team}: herdr app naming failed: {e}")
