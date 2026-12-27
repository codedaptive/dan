"""The team records and database snapshots used after publication."""

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class TextResult(Protocol):
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


class ToolCommand(Protocol):
    """Capture both streams as text, inherit input and preserve nonzero exits and start errors.

    A given env is the child's whole environment: it replaces the inherited one and is not merged with it."""

    def __call__(
        self, args: list[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None
    ) -> TextResult: ...


class IndexBackup(Protocol):
    def nodes(self, database: Path, path: str) -> list[tuple] | None:
        """Return kind, name and inclusive line bounds, or None if the table cannot be read."""
        ...

    def snapshot(self, source: Path, target: Path) -> None:
        """Copy a committed database to a fresh staging path. Failures raise OSError."""
        ...
