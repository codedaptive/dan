"""J7's two gate operations and the additional receipt operations needed until cutover."""
from pathlib import Path
from typing import Protocol

from dan.model.jin import Proof


class Jin(Protocol):
    def prove(self, root: Path, *, base: str | None = None, env: dict[str, str] | None = None) -> Proof:
        """One batch. Only exit 0 passes. The caller decides whether to repeat exit 5."""
        ...

    def proven(self, root: Path, commit: str | None = None, *, env: dict[str, str] | None = None) -> Proof:
        """Read results on a commit or the working tree. Never run checks."""
        ...


class ReceiptJin(Jin, Protocol):
    """Legacy JSON and exits. Use run_checks with explicit selectors. Generic prove refuses selection."""
    def version(self, root: Path, *, env: dict | None = None) -> tuple[int, ...]: ...
    def checks(self, root: Path, *, env: dict | None = None) -> dict: ...
    def commit_receipts(self, root: Path, commit: str, *, env: dict | None = None) -> dict: ...
    def receipt(self, root: Path, result_id: str, *, env: dict | None = None) -> dict: ...
    def status(self, root: Path, selectors: tuple[str, ...] = (), *, level: str | None = None,
               env: dict | None = None) -> dict: ...
    def run_checks(self, root: Path, selectors: tuple[str, ...] = (), *, level: str | None = None,
                   fresh: bool = False, failed: bool = False, command: tuple[str, ...] = (),
                   env: dict | None = None) -> dict: ...
