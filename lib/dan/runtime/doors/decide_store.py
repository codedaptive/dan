from typing import Protocol

from .decide_entry import DecideEntry


class DecideStore(Protocol):
    def file(self, entry: DecideEntry) -> object: ...
    def entries(self, subject: str) -> list[DecideEntry] | None: ...
