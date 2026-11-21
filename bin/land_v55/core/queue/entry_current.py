# entry_current: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def entry_current(e: dict) -> bool:
    """Check for the fields queue_entry writes after Stage 2 and Stage 3 needs; this checks presence, not values."""
    return all(key in e for key in ("wo", "tip", "base", "zones", "review"))
