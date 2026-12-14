"""The ref a work order tree's own commits are counted from."""


def own_since(rec, zone):
    """The ref a tree's commits of its own are counted from: under v5.5 (record "v55" exactly true) its zone bookmark
    (the record's bookmark, else zone/<zone>), so work joined into the zone is not stalled work; a v5.4 record, its
    base ("" without one)."""
    if rec.get("v55") is True:
        return rec.get("bookmark") or f"zone/{zone}"
    return rec.get("base") or ""
