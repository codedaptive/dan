import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Self

from dan.model.errors import TextError
from dan.model.files import FilePath
from dan.ports.files import Files
from dan.ports.memory_catalog import MemoryCatalog


class TomlMemoryCatalog(MemoryCatalog):
    def __init__(self, files: Files, path: FilePath) -> None:
        self._files = files
        self._path = path

    @classmethod
    def for_product(cls, files: Files, catalog_root: FilePath, product: str) -> Self:
        return cls(files, Path(catalog_root) / "products" / product / "memory-access.toml")

    def memory_access(self) -> Mapping[str, Mapping[str, object]]:
        try:
            table = tomllib.loads(self._files.read_text(self._path)).get("memory-access")
        except (OSError, TextError, tomllib.TOMLDecodeError):
            return {}
        if not isinstance(table, dict) or not all(isinstance(row, dict) for row in table.values()):
            return {}
        return table
