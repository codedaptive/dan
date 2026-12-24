from typing import Protocol


class TingStatus(Protocol):
    def ready(self, folder: str) -> bool: ...
