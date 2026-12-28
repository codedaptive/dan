"""In-memory herdr app. Keeps the last name given to each space and tab."""
from dan.model.herdr_app_error import HerdrAppError


class FakeHerdrApp:
    def __init__(self, available: bool = True, error: str | None = None):
        self.installed = available
        self.error = error
        self.spaces: dict[str, str] = {}
        self.tabs: dict[str, str] = {}

    def available(self) -> bool:
        return self.installed

    def name_space(self, space_id: str, name: str) -> None:
        self._check()
        self.spaces[space_id] = name

    def name_tab(self, space_id: str, tab_id: str, name: str) -> None:
        self._check()
        self.tabs[tab_id] = name

    def _check(self) -> None:
        if self.error is not None:
            raise HerdrAppError(self.error)
        if not self.installed:
            raise HerdrAppError("herdr-app is not installed")
