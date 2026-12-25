from __future__ import annotations


def docs_cut(rec: dict) -> bool:
    """Whether the work order record rec is a staff-as-orc cut: zone orc with no goal and no done."""
    return rec.get("zone") == "orc" and not rec.get("goal") and not rec.get("done")
