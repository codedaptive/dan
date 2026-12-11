from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_answer(rows: list[dict], P: str | None, C: str, B: str | None, reason: str | None) -> dict:
    """bisect_blame's bisect answer, for the target tests that do not fail at the bisect's base: rows are the
    published rows whose land is B, or C's rows when the bisect is undecided. One row: its zone, and a note naming its
    squash. Several (members the bisect can't split): zone None and a note naming every member, so
    open_validation_finding sends the order to validation_zone, the zone that owns the failing code."""
    bisect = {"from": P, "to": C, "breaking": B, "reason": reason}
    if len(rows) == 1:
        entry = rows[0]
        note = (f"; bisect {P[:10]}..{C[:10]} names {B[:10]}, squash {entry['change_id']} from zone/{entry['zone']}"
                if B else f"; bisect undecided ({reason}): sent to zone/{entry['zone']}, which published C {C[:10]}")
        return {"zone": entry["zone"], "note": note, "bisect": bisect}
    members = ", ".join(f"{entry['change_id']} from zone/{entry['zone']}" for entry in rows)
    note = (f"; bisect {P[:10]}..{C[:10]} names {B[:10]}, which lands squashes {members}" if B
            else f"; bisect undecided ({reason}): C {C[:10]} publishes squashes {members}")
    return {"zone": None, "note": note + ": sent to the zone that owns the failing code", "bisect": bisect}
