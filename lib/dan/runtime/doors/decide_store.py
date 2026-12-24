from typing import Protocol

from dan.model.moot_failure import MootFailure

from .decide_entry import DecideEntry


class DecideStore(Protocol):
    def file(self, entry: DecideEntry) -> object: ...
    def entries(self, subject: str) -> list[DecideEntry] | MootFailure: ...
    def milestone(self, product: str) -> DecideEntry | MootFailure | None: ...
