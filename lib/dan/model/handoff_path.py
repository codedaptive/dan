from pathlib import Path

from dan.model.handoffs_dir import HANDOFFS_DIR
from dan.model.team_memory_error import TeamMemoryError

OLD_HANDOFF_PATH = Path("ledger/reports/handoff.md")


def handoff_path(ledger: Path, seat: str) -> Path:
    if seat in ("", ".", "..") or "/" in seat:
        raise TeamMemoryError(f"invalid seat {seat}")
    return ledger / HANDOFFS_DIR.relative_to("ledger") / f"{seat}.md"
