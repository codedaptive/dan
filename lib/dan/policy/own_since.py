"""The ref a work order tree's own commits are counted from."""


def own_since(rec, zone):
    """The ref a tree's commits of its own are counted from: its zone bookmark (the record's bookmark, else
    zone/<zone>), so work joined into the zone is not stalled work."""
    return rec.get("bookmark") or f"zone/{zone}"
