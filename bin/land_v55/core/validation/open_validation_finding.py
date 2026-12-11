# open_validation_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def open_validation_finding(team: Team, C: str, test: dict, when: str, blame: dict | None = None) -> None:
    """Allocate and route one real failure while the caller holds FindingsLock; a load failure never reaches it
    (sort_failures; SPEC v5.5 Stage 7 step 5, creator #7311). Under [land] v55 a failure at a published
    commit goes to the zone whose squash made it when one squash alone published that commit (§10; published_zone);
    otherwise, a batch's commit included, to the zone the test belongs to (validation_zone:
    the test owner map's zone, else the zone owning its path, the orchestrator on a tie). A bisect's blame
    (bisect_blame) overrides both: a test it names under "at_base" (failing at the bisect's base too) goes to
    validation_zone's zone with that note and bisect record; any other test, when the blame carries a bisect answer,
    goes to the blamed zone, or to validation_zone's when the answer names several squashes and no zone. The finding's
    `what` then ends with the blame's note and it keeps the blame's bisect. The REQUEST asks
    for the fix in the zone's next squash (squash --fixes) under [land] v55, and for a work order landed with land
    --fixes otherwise."""
    items = load_findings(team, "validation")
    fid = f"validation#{len(items) + 1}"
    zone = (team.v55 and published_zone(team, C)) or validation_zone(team, test["name"])
    what = f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} in validation at C {C[:10]}"
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "validation", "also": [], "feature": "validation", "wos": [],
                  "zone": zone, "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "commits": [C]})
    if blame := _test_blame(blame, test["name"]):
        zone, what = blame.get("zone") or validation_zone(team, test["name"]), what + blame["note"]
        items[-1].update(zone=zone, what=what, bisect=blame["bisect"])
    save_findings(team, "validation", items)
    team.notify(team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}", "REQUEST",
                f"FIX-FORWARD {fid} | zone {zone} | test {test['name']} | C {C[:10]} | {what}. "
                + (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land "
                   f"{team.manifest} squash {zone} --fixes {fid}." if team.v55 else
                   f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}.")
                + landing_fix_note(team, C))


def _test_blame(blame: dict | None, name: str) -> dict | None:
    """The part of bisect_blame's answer for the test name: its "at_base" blame when it names the test, else the
    bisect answer when there is one (it carries a note), else none."""
    if not blame:
        return None
    if name in blame.get("at_base", {}).get("tests", ()):
        return blame["at_base"]
    return blame if "note" in blame else None
