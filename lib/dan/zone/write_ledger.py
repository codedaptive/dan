"""Write a lane's ledger rows, keeping the ledger files out of git."""
from dan.zone.exclude_ledger import exclude_ledger
from dan.zone.read_ledger import LEDGER
from dan.zone.storage import write_in_place


def write_ledger(root, rows, *, ports):
    exclude_ledger(root, ports=ports)
    write_in_place(root / LEDGER, "".join(f"{n} · {s} · {w}\n" for n, s, w in rows), ports=ports)
