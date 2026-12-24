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

    @property
    def path(self) -> FilePath:
        return self._path

    def _read(self) -> tuple[Mapping[str, Mapping[str, object]], str | None]:
        try:
            if not self._files.exists(self.path):
                return {}, f"missing memory policy: {self.path}"
            table = tomllib.loads(self._files.read_text(self.path)).get("memory-access")
        except (OSError, TextError):
            return {}, f"unreadable memory policy: {self.path}"
        except tomllib.TOMLDecodeError:
            return {}, f"malformed TOML in {self.path}"
        if not isinstance(table, dict) or not all(isinstance(row, dict) for row in table.values()):
            return {}, f"malformed [memory-access] in {self.path}"
        return table, None

    def fault(self) -> str | None:
        return self._read()[1]

    def memory_access(self) -> Mapping[str, Mapping[str, object]]:
        return self._read()[0]
