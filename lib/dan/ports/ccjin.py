"""Proofs and file registrations on the current worktree."""
from pathlib import Path
from typing import Protocol

from dan.model.jin import Proof


class Jin(Protocol):
    def prove(self, root: Path, *, level: str, base: str | None = None, within: str | None = None,
              env: dict[str, str] | None = None) -> Proof:
        """Run one proof and return its answer; exit 5 (tests left to run) is returned to the caller, not repeated."""
        ...

    def start_prove(self, root: Path, *, level: str, env: dict, log: str, nice: int,
                    base: str | None = None, within: str | None = None) -> int:
        """Start a batch on an admitted queue ticket. The runner owns continuation."""
        ...

    def tests_for(self, root: Path, files: list[str], *, env: dict | None = None) -> list[dict[str, str]]: ...
