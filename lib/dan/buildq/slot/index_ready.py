from typing import Protocol


class IndexReady(Protocol):
    def ready(self, folder: str) -> bool: ...
