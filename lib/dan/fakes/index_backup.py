"""Committed database images in the team's in-memory files."""

from dataclasses import dataclass, field
from pathlib import Path

from dan.ports.files import Files


@dataclass
class MemoryBackup:
    files: Files
    symbols: dict[Path, dict[str, list[tuple]]] = field(default_factory=dict)

    def nodes(self, database: Path, path: str) -> list[tuple] | None:
        if database not in self.symbols or not self.files.exists(database):
            return None
        return list(self.symbols[database].get(path, ()))

    def snapshot(self, source: Path, target: Path) -> None:
        image = self.files.read_bytes(source)
        if image and not image.startswith(b"SQLite format 3\0"):
            raise OSError("file is not a database")
        self.files.write(target, image)
