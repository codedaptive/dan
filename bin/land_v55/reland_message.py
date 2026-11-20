from __future__ import annotations


def reland_message(wo: str) -> str:
    """The commit message for migrate's reland of a reverted item. The title names the work order and is built from it
    alone, so no historical git title or commit id reaches the reland commit or the landing's subjects."""
    return f"{wo}: bring back the work taken off exchange before the v5 move\n"
