"""The open requests of a lane's ledger, as [name, stage, worktrees] rows."""
from pathlib import Path

from dan.zone.ports import Ports
from dan.zone.read_ledger_lines import LEDGER as LEDGER, read_ledger_lines


def read_ledger(root: Path, *, ports: Ports) -> list[list[str]]:
    return read_ledger_lines(root, ports=ports)[0]
