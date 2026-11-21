# queue_notices: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_notices(team: Team, rec: dict, a) -> None:
    rec["interface"] = interface_changes(team, rec)
    try:
        rec["api"] = api_delta(team, rec)
    except Exception as e:               # informational: never stops a landing
        rec["api"] = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
    told = set(rec.get("interface_told", []))
    for sym, zones in rec["interface"].items():
        for z in zones:
            if f"{sym}|{z}" in told:
                continue                # a retry must not repeat an interface notice
            told.add(f"{sym}|{z}")
            team.notify(f"Coord-{z}", "NOTE", f"Interface change coming from zone {rec['zone']} ({rec['wo']}): {sym}. "
                                              "Do not add callers to the old form; your work continues.")
    rec["interface_told"] = sorted(told)
    tag_wo(team, rec, getattr(a, "feature", None), getattr(a, "fixes", None), replace=True)
    if getattr(a, "doc_level", None):
        rec.setdefault("doc_level", []).append({"level": a.doc_level, "doc": getattr(a, "doc", None)})
