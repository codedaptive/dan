from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_members(rec: dict) -> list[dict]:
    """The landings a waiting record holds, in approval order: a batch record's "batch" members (SPEC v5.5 §8), or
    the record itself when one squash landed."""
    return rec["batch"] if "batch" in rec else [rec]
