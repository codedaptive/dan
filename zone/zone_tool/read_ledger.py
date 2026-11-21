"""The open requests of a lane's ledger, as [name, stage, worktrees] rows."""
from zone_tool.constants import LEDGER


def read_ledger(root):
    path = root / LEDGER
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            parts = [p.strip() for p in line.split("·")]
            if len(parts) == 3:
                rows.append(parts)
    return rows
