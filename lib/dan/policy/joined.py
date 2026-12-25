def joined(rec: dict) -> bool:
    """Return whether the landing tool marked this work order as joined."""
    return "joined" in rec
