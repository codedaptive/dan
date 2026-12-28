import json

from dan.model.herdr_app_error import HerdrAppError
from dan.model.herdr_app_unknown import HerdrAppUnknown


class FakeHerdrApp:
    def __init__(self, available: bool = True, error: str | None = None):
        self.installed = available
        self.error = error
        self.spaces: dict[str, str] = {}
        self.tabs: dict[str, str] = {}
        self.known_spaces: set[str] = set()
        self.known_tabs: set[str] = set()
        self.calls: list[tuple] = []

    def know_space(self, space_id: str) -> None:
        self.known_spaces.add(space_id)

    def know_tab(self, tab_id: str) -> None:
        self.known_tabs.add(tab_id)

    def available(self) -> bool:
        self.calls.append(("available",))
        return self.installed

    def name_space(self, space_id: str, name: str) -> None:
        self.calls.append(("name_space", space_id, name))
        self._check()
        if space_id not in self.known_spaces:
            raise HerdrAppUnknown(f"no space {json.dumps(space_id)}")
        self.spaces[space_id] = name

    def name_tab(self, space_id: str, tab_id: str, name: str) -> None:
        self.calls.append(("name_tab", space_id, tab_id, name))
        self._check()
        if tab_id not in self.known_tabs:
            raise HerdrAppUnknown(f"no tab {json.dumps(tab_id)}")
        self.tabs[tab_id] = name

    def _check(self) -> None:
        if self.error is not None:
            raise HerdrAppError(self.error)
        if not self.installed:
            raise HerdrAppError("herdr-app is not installed")
