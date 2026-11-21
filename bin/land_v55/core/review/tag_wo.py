# tag_wo: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def tag_wo(team, rec, feature, fixes, replace=False):
    """Tag a work order with its feature and the findings and slow-tests follow-ups it fixes. Every id in fixes must
    be an open finding or an open slow-tests follow-up, and is checked before tag_wo changes rec or the feature file
    (a land's caller has already updated the record by then). A land (replace=True) with fixes makes them the whole
    list, removing a list left empty, and keeps both lists when fixes is absent or empty; wo-tag (replace=False) adds
    to them."""
    check_fix_ids(team, fixes)
    if feature:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", feature):
            die(f"feature name {feature!r}: letters, digits, '.', '_' and '-' only")
        rec["feature"] = feature
        with Lock(team):
            fr = load_feature(team, feature)
            fr["tagged"] = True
            save_feature(team, fr)
    if not fixes:
        return
    slow = {fid for fid in fixes if re.fullmatch(r"slow#\d+", fid)}
    for key, ids in (("fixes", set(fixes) - slow), ("slow_fixes", slow)):
        kept = ids if replace else ids | set(rec.get(key, []))
        if kept:
            rec[key] = sorted(kept)
        else:
            rec.pop(key, None)
