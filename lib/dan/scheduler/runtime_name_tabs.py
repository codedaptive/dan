from __future__ import annotations

from collections.abc import Iterable

from dan.manifest.tab_label import tab_label
from dan.model.herdr_app_error import HerdrAppError

from .constants import HERDR_NAME_DEADLINE_S
from .herdr_app_unknown import herdr_app_unknown


def name_tabs(self, tabs: Iterable[str], *, tick: bool = False) -> None:
    tabs = list(dict.fromkeys(tabs))
    if tick:
        _forget_unused(self, tabs)
        if not self.space_named and _space_deadline_passed(self):
            return
        tabs = _due(self, tabs)
    else:
        self.space_never_adopted = self.space_refused = False
        self.given_up_tabs.difference_update(tabs)
    space_due = not (self.space_named or self.space_refused)
    if not (tabs or tick and space_due) or not _app_found(self):
        return
    team = self.team.product
    errors: list[HerdrAppError] = []
    if space_due and not _name_space(self, team, errors):
        return
    for tab in tabs:
        if tab not in self.named_tabs:
            _name_tab(self, team, tab, errors)
    if errors:
        self.log(f"{team}: herdr app naming failed: {errors[0]}")


def _name_space(self, team: str, errors: list[HerdrAppError]) -> bool:
    try:
        self.herdr_app.name_space(team, team)
    except HerdrAppError as e:
        if herdr_app_unknown(e):
            if self.space_unknown_since is None:
                self.space_unknown_since = self.clock.monotonic()
            return False
        self.space_unknown_since, self.space_refused = None, True
        errors.append(e)
    else:
        self.space_named = True
    return True


def _name_tab(self, team: str, tab: str, errors: list[HerdrAppError]) -> None:
    try:
        self.herdr_app.name_tab(team, tab_label(team, tab), tab)
    except HerdrAppError as e:
        if herdr_app_unknown(e):
            self.unknown_tab_since.setdefault(tab, self.clock.monotonic())
        else:
            _give_up(self, tab)
            errors.append(e)
    else:
        self.named_tabs.add(tab)
        self.unknown_tab_since.pop(tab, None)


def _app_found(self) -> bool:
    if self.herdr_app_found is None:
        self.herdr_app_found = self.herdr_app.available()
        if not self.herdr_app_found:
            self.log(f"{self.team.product}: no herdr app; its space and tabs are not named")
    return self.herdr_app_found


def _forget_unused(self, in_use: list[str]) -> None:
    self.named_tabs.intersection_update(in_use)
    self.given_up_tabs.intersection_update(in_use)
    self.unknown_tab_since = {tab: since for tab, since in self.unknown_tab_since.items() if tab in in_use}


def _space_deadline_passed(self) -> bool:
    if self.space_never_adopted:
        return True
    if not _past_deadline(self, self.space_unknown_since):
        return False
    team = self.team.product
    self.log(f"{team}: herdr app never adopted space {team}; not named")
    self.space_unknown_since, self.space_never_adopted = None, True
    return True


def _due(self, in_use: list[str]) -> list[str]:
    due = []
    for tab in in_use:
        if tab in self.named_tabs or tab in self.given_up_tabs:
            continue
        if not _past_deadline(self, self.unknown_tab_since.get(tab)):
            due.append(tab)
            continue
        team = self.team.product
        self.log(f"{team}: herdr app never adopted {tab_label(team, tab)}; not named")
        _give_up(self, tab)
    return due


def _past_deadline(self, since: float | None) -> bool:
    return since is not None and self.clock.monotonic() - since >= HERDR_NAME_DEADLINE_S


def _give_up(self, tab: str) -> None:
    self.unknown_tab_since.pop(tab, None)
    self.given_up_tabs.add(tab)
