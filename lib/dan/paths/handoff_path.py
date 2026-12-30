from collections.abc import Callable
from pathlib import Path


def handoff_path(ledger: Path, *, read_exists: Callable[[Path], bool] | None = None) -> Path:
    canonical = ledger / "reports" / "handoff.md"
    if read_exists is None or read_exists(canonical):
        return canonical
    legacy = ledger / "handoff.md"
    return legacy if read_exists(legacy) else canonical
