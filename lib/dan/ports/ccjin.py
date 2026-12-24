"""Proofs and file registrations on the current worktree."""
from pathlib import Path
from typing import Protocol

from dan.model.jin import Proof


class Jin(Protocol):
    def declared_levels(self, root: Path, *, env: dict[str, str] | None = None) -> list[str] | None: ...

    def prove(self, root: Path, *, level: str, base: str | None = None, within: str | None = None,
              env: dict[str, str] | None = None) -> Proof:
        ...

    def proven(self, root: Path, *, level: str, zone: str | None = None,
               env: dict[str, str] | None = None) -> dict: ...

    def start_prove(self, root: Path, *, level: str, env: dict, log: str, nice: int,
                    base: str | None = None, within: str | None = None) -> int:
        """Start a batch on an admitted queue ticket. The runner owns continuation."""
        ...

    def tests_for(self, root: Path, files: list[str], *, env: dict | None = None) -> list[dict[str, str]]: ...
