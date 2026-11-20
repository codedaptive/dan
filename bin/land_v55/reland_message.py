from __future__ import annotations


def reland_message(wo: str) -> str:
    """The commit message for migrate's reland of a reverted item. The title names the work order and is built from it
    alone, so no historical git title or commit id reaches the message migrate writes for the reland commit, on the
    clean path or, after a failed revert, into MERGE_MSG for its lead (a MERGE_MSG there before the revert is left as
    it was), nor the landing's subjects."""
    return f"{wo}: bring back the work taken off exchange before the v5 move\n"
