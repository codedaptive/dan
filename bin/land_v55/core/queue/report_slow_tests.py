# report_slow_tests: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def report_slow_tests(team, flag: dict | None, head: str, stage_label: str, source: dict,
                      changed: Iterable[str] = (), *,
                      request: Callable[[object, dict], str] = slow_followup_request) -> None:
    """Open or find the zone's follow-up (open_slow_followup: source carries the work order's own zone, changed the
    files the landing changed; v5.5's G4 and G7 sources carry no zone, so they pass none), tell the zone only when it
    was opened, with request(team, entry) as the REQUEST (slow_followup_request by default; a zone's ZITs and G7 pass
    slow_squash_request), and the orchestrator either way; logs any error and never raises (R-35: a flag, never a
    hold)."""
    if flag is None:
        return
    try:
        entry, opened = open_slow_followup(team, flag, source, now(), changed)
        if opened:
            team.notify(zone_session(team, entry["zone"]), "REQUEST", request(team, entry))
        if opened:
            followup = f"follow-up {entry['id']} opened for zone {entry['zone']}"
        elif entry.get("state") == "open":
            followup = f"follow-up {entry['id']} is already open for zone {entry['zone']}"
        else:
            followup = (f"same slowest step as {entry['id']}, whose report landed in {entry['closed_by']}: no new "
                        f"follow-up within {REPEAT_HOURS} h of it, recorded on {entry['id']}")
        team.notify(team.c("orchestrator", "orc"), "NOTE", slow_tests_note(head, stage_label, flag, followup))
    except Exception as ex:
        team.log({"time": now(), "slow_tests_error": f"{type(ex).__name__}: {ex}"})
