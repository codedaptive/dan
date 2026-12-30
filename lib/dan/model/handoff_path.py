from pathlib import Path

from dan.model.handoffs_dir import HANDOFFS_DIR
from dan.model.require_seat import require_seat

OLD_HANDOFF_PATH = Path("ledger/reports/handoff.md")


def handoff_path(ledger: Path, seat: str) -> Path:
    require_seat(seat)
    return ledger / HANDOFFS_DIR.relative_to("ledger") / f"{seat}.md"
