# tell_dependents: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def tell_dependents(team, rec, landed, docs):
    """After a landing that changed a zone's SPEC or INTERFACE: every zone that depends on it and has no open work
    order (those are told when integration moves at promotion) gets one line in its ledger's reports/dependency-changes.md.
    A lab never promotes, so there every dependent zone gets the line, open work order or not (D468).
    No message; nothing is woken (Bob, 2026-11-09). Its coordinator reads the file at start-up and empties it.
    The dependents are what the zone's own owned folders and files reach (its globs left out), in the work order's
    tree while it is there, else the repo: a SPEC or INTERFACE under docs/ outside an owned documents-only entry
    (D589) is in no zone's scope and reaches nothing (D486), so the work order's recorded reach cannot name them. A
    zone that owns only globs uses that reach."""
    if not docs:
        return
    open_zones = set() if team.lab else {rec.get("zone") for _, rec in open_records(team)}
    summary = (out(team.repo, "log", "--no-merges", "--format=%s", f"{landed}^..{rec['tip']}").splitlines() or [""])[-1] \
        if rec.get("tip") else ""
    own = [p for p in team.zones.get(rec["zone"], []) if not any(ch in p for ch in "*?[")]
    tree = rec["tree"] if rec.get("tree") and Path(rec["tree"]).is_dir() else team.repo
    for z in (reach(team, tree, own) if own else rec.get("reach", [])):
        lane = team.root / "workcrews" / z
        if z == rec["zone"] or z in open_zones or not lane.is_dir():
            continue
        f = lane / "ledger" / "reports" / "dependency-changes.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a") as fh:
            for d in docs:
                fh.write(f"- {dt.date.today().isoformat()} {rec['zone']} changed {d} at {landed[:10]} ({rec['wo']}"
                         f"{': ' + summary if summary else ''}). Diff: git -C {team.repo} show {landed} -- {d}\n")
