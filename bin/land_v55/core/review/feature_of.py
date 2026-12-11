# feature_of: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def feature_of(rec):
    """A work order's feature; one with no tag is a feature of one (Bob's condition 2)."""
    return rec.get("feature") or rec["wo"]
