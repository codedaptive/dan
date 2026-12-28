from __future__ import annotations

from collections.abc import Iterable

from dan.manifest.tab_label import tab_label
from dan.model.herdr_app_error import HerdrAppError

from .constants import HERDR_NAME_DEADLINE_S


def name_tabs(self, tabs: Iterable[str], *, tick: bool = False) -> None:
    tabs = list(dict.fromkeys(tabs))
    if tick:
        _forget_unused(self, tabs)
        if not self.space_named and _space_deadline_passed(self):
            return
        tabs = _due(self, tabs)
    else:
        self.space_never_adopted = False
        self.given_up_tabs.difference_update(tabs)
    if not (tabs or tick and not self.space_named) or not _app_found(self):
        return
    team = self.team.product
    if not (self.space_named or _name_space(self, team)):
        return
    for tab in tabs:
        if tab not in self.named_tabs:
            _name_tab(self, team, tab)


def _name_space(self, team: str) -> bool:
    try:
        self.herdr_app.name_space(team, team)
    except HerdrAppError as e:
        self.space_failure = _failure(self, self.space_failure, e)
        return False
    self.space_named = True
    return True


def _name_tab(self, team: str, tab: str) -> None:
    try:
        self.herdr_app.name_tab(team, tab_label(team, tab), tab)
    except HerdrAppError as e:
        self.tab_failures[tab] = _failure(self, self.tab_failures.get(tab), e)
    else:
        self.named_tabs.add(tab)
        self.tab_failures.pop(tab, None)


def _failure(self, earlier: tuple[float, str] | None, error: HerdrAppError) -> tuple[float, str]:
    return self.clock.monotonic() if earlier is None else earlier[0], str(error)


def _app_found(self) -> bool:
    if self.herdr_app_found is None:
        self.herdr_app_found = self.herdr_app.available()
        if not self.herdr_app_found:
            self.log(f"{self.team.product}: no herdr app; its space and tabs are not named")
    return self.herdr_app_found


def _forget_unused(self, in_use: list[str]) -> None:
    self.named_tabs.intersection_update(in_use)
    self.given_up_tabs.intersection_update(in_use)
    self.tab_failures = {tab: failure for tab, failure in self.tab_failures.items() if tab in in_use}


def _space_deadline_passed(self) -> bool:
    if self.space_never_adopted:
        return True
    if not _past_deadline(self, self.space_failure):
        return False
    team = self.team.product
    self.log(f"{team}: herdr app did not name space {team}: {self.space_failure[1]}; given up")
    self.space_failure, self.space_never_adopted = None, True
    return True


def _due(self, in_use: list[str]) -> list[str]:
    due = []
    for tab in in_use:
        if tab in self.named_tabs or tab in self.given_up_tabs:
            continue
        failure = self.tab_failures.get(tab)
        if not _past_deadline(self, failure):
            due.append(tab)
            continue
        team = self.team.product
        self.log(f"{team}: herdr app did not name {tab_label(team, tab)}: {failure[1]}; given up")
        _give_up(self, tab)
    return due


def _past_deadline(self, failure: tuple[float, str] | None) -> bool:
    return failure is not None and self.clock.monotonic() - failure[0] >= HERDR_NAME_DEADLINE_S


def _give_up(self, tab: str) -> None:
    self.tab_failures.pop(tab, None)
    self.given_up_tabs.add(tab)
