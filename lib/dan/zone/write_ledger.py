"""Write a lane's ledger rows, keeping the ledger files out of git."""
from collections.abc import Iterable
from pathlib import Path

from dan.zone.exclude_ledger import exclude_ledger
from dan.zone.ports import Ports
from dan.zone.read_ledger import LEDGER
from dan.zone.storage import write_in_place


def write_ledger(root: Path, rows: Iterable[Iterable[str]], others: Iterable[str] = (), *, ports: Ports) -> None:
    exclude_ledger(root, ports=ports)
    lines = [f"{n} · {s} · {w}\n" for n, s, w in rows]
    lines.extend(f"{line}\n" for line in others)
    write_in_place(root / LEDGER, "".join(lines), ports=ports)
