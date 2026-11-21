"""Write a lane's ledger rows, keeping the ledger files out of git."""
from zone_tool.constants import LEDGER
from zone_tool.exclude_ledger import exclude_ledger


def write_ledger(root, rows):
    exclude_ledger(root)
    (root / LEDGER).write_text("".join(f"{n} · {s} · {w}\n" for n, s, w in rows))
