# doc_fix_move_tip: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def doc_fix_move_tip(rec: dict, records: list[tuple[Path, dict]], old: str, new: str, changed: list[str]) -> None:
    """move_doc_fix_tip over rec and doc_fix_records' records: the entry, the review row, the partners' rows."""
    move_doc_fix_tip(rec, records[0][1], records[1][1], [r for _, r in records[2:]], old, new, changed)
