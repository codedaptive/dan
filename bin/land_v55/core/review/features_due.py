# features_due: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def features_due(team, force=None):
    """Start a review round for every feature that is complete: a feature of one at once; a tagged feature when
    feature-done was said and none of its work orders is open, or none is open and its last landing is older than
    feature_wait_hours. One REQUEST per owner for all features started together."""
    if not ra(team)["enabled"]:
        return []
    wait = ra(team)["feature_wait_hours"] * 3600
    started = []
    for p in sorted((team.dir / "features").glob("*.json")):
        try:
            fr = json.loads(p.read_text())
        except ValueError:
            continue
        todo = unreviewed(fr)
        if not todo:
            continue
        if fr.get("tagged") and fr["feature"] != force:
            if open_tagged(team, fr["feature"]):
                continue
            last = max(dt.datetime.fromisoformat(x["time"]).timestamp() for x in todo)
            if not fr.get("done") and time.time() - last < wait:
                continue
        rnd = {"n": len(fr["rounds"]) + 1, "time": now(), "wos": [x["wo"] for x in todo], "reviewed": {}}
        fr["rounds"].append(rnd)
        save_feature(team, fr)
        started.append((fr, rnd, todo))
    if started:
        notify_owners(team, started)
    return started
