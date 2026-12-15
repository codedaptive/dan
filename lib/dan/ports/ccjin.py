"""J7's two gate operations and the additional receipt operations needed until cutover."""

from pathlib import Path
from typing import Protocol

from dan.model.jin import Proof
from dan.model.process import Capture, Result


class Jin(Protocol):
    def prove(self, root: Path, *, base: str | None = None, env: dict[str, str] | None = None) -> Proof:
        """One batch. Only exit 0 passes. The caller decides whether to repeat exit 5."""
        ...

    def proven(self, root: Path, commit: str | None = None, *, env: dict[str, str] | None = None) -> Proof:
        """Read results on a commit or the working tree. Never run checks."""
        ...


class ProofJin(Jin, Protocol):
    """Jin 2 jobs and current file registrations."""

    def start_prove(self, root: Path, *, env: dict, log: str, nice: int) -> int:
        """Start one detached batch on the shared process port, appending output to log."""
        ...

    def tests_for(self, root: Path, files: list[str], *, env: dict | None = None) -> list[dict[str, str]]:
        """Current registrations with test, file, outcome and result_id."""
        ...


class ReceiptJin(Jin, Protocol):
    """Legacy JSON and exits. Use run_checks with explicit selectors. Generic prove refuses selection."""

    def start_checks(self, root: Path, selectors: list[str], *, env: dict) -> int:
        """Start one streaming Jin 1 run on the invocation's process port. Return its job id."""
        ...

    def capture(
        self,
        root: Path,
        words: list[str],
        *,
        env: dict | None = None,
        capture: Capture = "both",
        stdin: bytes | None = None,
        log: str | None = None,
    ) -> Result:
        """Preserve raw Jin 1 exits and output, including status 6, flaky 7 and invalid answers."""
        ...

    def answer(self, root: Path, words: list[str], *, env: dict, tail: bool = False) -> tuple[dict | None, str, str]:
        """Legacy response, invalid stdout and captured stderr. Without tail, inherit stderr."""
        ...

    def display(self, root: Path, words: tuple[str, ...], *, env: dict) -> int: ...
    def execute(self, root: Path, command: list[str], *, env: dict) -> int: ...
    def version(self, root: Path, *, env: dict | None = None) -> tuple[int, ...]: ...
    def checks(self, root: Path, *, env: dict | None = None) -> dict: ...
    def commit_receipts(self, root: Path, commit: str, *, env: dict | None = None) -> dict: ...
    def receipt(self, root: Path, result_id: str, *, env: dict | None = None) -> dict: ...
    def status(
        self, root: Path, selectors: tuple[str, ...] = (), *, level: str | None = None, env: dict | None = None
    ) -> dict: ...
    def run_checks(
        self,
        root: Path,
        selectors: tuple[str, ...] = (),
        *,
        level: str | None = None,
        fresh: bool = False,
        failed: bool = False,
        command: tuple[str, ...] = (),
        env: dict | None = None,
    ) -> dict: ...
