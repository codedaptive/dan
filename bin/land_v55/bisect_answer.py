from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_answer(entry: dict, P: str | None, C: str, B: str | None, reason: str | None) -> dict:
    """bisect_blame's answer: entry is the published row of B, or of C when the bisect is undecided."""
    note = (f"; bisect {P[:10]}..{C[:10]} names {B[:10]}, squash {entry['change_id']} from zone/{entry['zone']}" if B
            else f"; bisect undecided ({reason}): sent to zone/{entry['zone']}, which published C {C[:10]}")
    return {"zone": entry["zone"], "note": note, "bisect": {"from": P, "to": C, "breaking": B, "reason": reason}}
