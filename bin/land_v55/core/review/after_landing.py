# after_landing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def after_landing(team, recs):
    """Close named fixes and register feature rounds for test-writing work after landing."""
    for rec in recs:
        for fid in rec.get("fixes") or []:
            update_finding(team, fid, state="closed", fixed_by=rec["wo"], closed=now())
    if not ra(team)["enabled"]:
        return
    for rec in recs:
        if rec.get("made_by") == "codeteam-land":
            continue
        fr = load_feature(team, feature_of(rec))
        fr["landed"].append({"wo": rec["wo"], "zone": rec["zone"], "hash": rec.get("landed_commit"), "time": now(),
                             "review": "before"})
        save_feature(team, fr)
    features_due(team)
