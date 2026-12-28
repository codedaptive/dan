"""Names for the spaces and tabs the herdr app shows."""
from typing import Protocol


class HerdrApp(Protocol):
    def available(self) -> bool: ...

    def name_space(self, space_id: str, name: str) -> None: ...

    def name_tab(self, space_id: str, tab_id: str, name: str) -> None: ...
