"""Separate open requests from the ledger lines carried through unchanged."""
from pathlib import Path

from dan.zone.ports import Ports

LEDGER = ".ledger.md"
KEPT_PREFIX = "kept:"


def read_ledger_lines(root: Path, *, ports: Ports) -> tuple[list[list[str]], list[str]]:
    path = root / LEDGER
    if not ports.files.exists(path):
        return [], []
    lines = ports.files.read_bytes(path).decode("utf-8").split("\n")
    if lines[-1] == "":
        lines.pop()
    rows = []
    others = []
    for line in lines:
        if line.lstrip().startswith(KEPT_PREFIX) or line.count("·") != 2:
            others.append(line)
        else:
            rows.append([part.strip() for part in line.split("·")])
    return rows, others
