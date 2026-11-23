# open_recheck_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def open_recheck_finding(team: Team, row: dict, rec: dict, test: dict, when: str) -> None:
    """Create and route one test finding while the caller holds FindingsLock."""
    feature = feature_of(rec)
    items = load_findings(team, feature)
    fid = f"{feature}#{len(items) + 1}"
    wos = [row["wo"], *row["overlapping"]]
    what = (f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} at M {row['M'][:10]} "
            f"after an overlapping landing; overlapping work orders: {', '.join(row['overlapping'])}")
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "recheck", "also": [], "feature": feature, "wos": wos,
                  "zone": rec["zone"], "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "Ms": [row["M"]]})
    save_findings(team, feature, items)
    # A batch test (it carries "cause") failed because its steps could not run, so no work order is cut for it
    # (Orc ruling #11841) and the fix-tree note does not apply.
    route = (f"The steps could not run, so no code is at fault: fix the cause on the runner; the next recheck that no "
             f"longer refuses closes this finding; not real: codeteam-land {team.manifest} finding-drop {fid} "
             f"--reason <why>." if "cause" in test else
             f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}."
             + landing_fix_note(team, row["M"]))
    team.notify(team.c("orchestrator", "orc") if rec["zone"] == "orc" else f"Coord-{rec['zone']}", "REQUEST",
                f"FIX-FORWARD {fid} | zone {rec['zone']} | test {test['name']} | M {row['M'][:10]} | "
                f"work orders {', '.join(wos)} | {what}. {route}")
