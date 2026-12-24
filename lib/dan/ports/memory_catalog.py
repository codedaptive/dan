from collections.abc import Mapping
from typing import Protocol


class MemoryCatalog(Protocol):
    def memory_access(self) -> Mapping[str, Mapping[str, object]]: ...
