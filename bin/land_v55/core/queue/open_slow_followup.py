# open_slow_followup: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def open_slow_followup(team, flag: dict, source: dict, when: str, changed: Iterable[str]) -> tuple[dict, bool]:
    """Open a follow-up for followup_zone's zone (source's "zone" is the work order's own; changed, the files the
    landing changed), unless that zone has one open, or one whose report on the same slowest step landed within
    REPEAT_HOURS, which records the flag under `seen_again` instead: (entry, opened) (R-26: one open follow-up per
    zone; D499, D548)."""
    zone = followup_zone(team, flag["steps"][0]["step"], source.get("zone"), changed)
    with FindingsLock(team):
        items = load_slow_tests(team)
        found = next((x for x in items if x.get("zone") == zone and x.get("state") == "open"), None)
        if found:
            return found, False
        repeat = reported_repeat(items, zone, flag["steps"][0]["step"], when)
        if repeat:
            repeat.setdefault("seen_again", []).append({"when": when, "from": source, "total_s": flag["total_s"]})
            save_record(slow_tests_path(team), items)
            return repeat, False
        n = 1 + max((int(x["id"][5:]) for x in items if re.fullmatch(r"slow#\d+", x.get("id", ""))), default=0)
        entry = {"id": f"slow#{n}", "zone": zone, "opened": when, "from": source, "total_s": flag["total_s"],
                 "steps": flag["steps"], "state": "open", "closed": None, "closed_by": None}
        save_record(slow_tests_path(team), items + [entry])
    return entry, True
