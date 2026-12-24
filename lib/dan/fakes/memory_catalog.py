from collections.abc import Mapping

from dan.ports.memory_catalog import MemoryCatalog


class FakeMemoryCatalog(MemoryCatalog):
    def __init__(self, table: Mapping[str, Mapping[str, object]]) -> None:
        self.table = table

    def memory_access(self) -> Mapping[str, Mapping[str, object]]:
        return self.table
