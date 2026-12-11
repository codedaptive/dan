"""Write a lane's ledger rows, keeping the ledger files out of git."""
from zone_tool.exclude_ledger import exclude_ledger
from zone_tool.read_ledger import LEDGER


def write_ledger(root, rows):
    exclude_ledger(root)
    (root / LEDGER).write_text("".join(f"{n} · {s} · {w}\n" for n, s, w in rows))
