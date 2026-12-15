"""The team records and database snapshots used after publication."""

from pathlib import Path
from typing import Protocol


class TextResult(Protocol):
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


class ToolCommand(Protocol):
    """Capture both streams as text, inherit input and preserve nonzero exits and start errors."""

    def __call__(self, args: list[str], *, cwd: Path | None = None) -> TextResult: ...


class IndexBackup(Protocol):
    def nodes(self, database: Path, path: str) -> list[tuple] | None:
        """Return kind, name and inclusive line bounds, or None if the table cannot be read."""
        ...

    def snapshot(self, source: Path, target: Path) -> None:
        """Copy a committed database to a fresh staging path. Failures raise OSError."""
        ...
