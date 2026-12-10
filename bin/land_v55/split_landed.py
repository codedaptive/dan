from __future__ import annotations

# The fields a single landing's record holds for its squash; a batch record holds them in each member.
_MEMBER_KEYS = ("change_id", "commit", "zone", "position", "changed", "g6", "v55_set", "no_build")


def split_landed(rec: dict) -> tuple[list[dict], dict]:
    """A waiting record (SPEC v5.5 §8) as its members, in order, and its record-level fields. A batch record's
    members are its "batch" entries and its fields the rest. A single landing's record becomes one member, its
    _MEMBER_KEYS, with the rest (base, time, g7 and any other) its fields. The members are copies."""
    if "batch" in rec:
        return [dict(member) for member in rec["batch"]], {k: v for k, v in rec.items() if k != "batch"}
    return ([{k: rec[k] for k in _MEMBER_KEYS if k in rec}],
            {k: v for k, v in rec.items() if k not in _MEMBER_KEYS})
