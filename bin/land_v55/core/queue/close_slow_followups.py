# close_slow_followups: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def close_slow_followups(team, rec: dict, when: str) -> None:
    """Close each open follow-up the landed work order fixes and tell the designer to review its report (R-26).
    An id that is absent or no longer open is left as it is, with no write and no NOTE, so a --with set whose members
    all carry one id closes it once, by the first member landed, and the designer hears once."""
    for fid in rec.get("slow_fixes") or []:
        with FindingsLock(team):
            items = load_slow_tests(team)
            item = next((x for x in items if x.get("id") == fid and x.get("state") == "open"), None)
            if item is None:
                continue
            item.update(state="closed", closed=when, closed_by=rec["wo"])
            save_record(slow_tests_path(team), items)
        team.notify(designer_session(team), "NOTE",
                    f"{fid}'s report landed in {rec['wo']}: review it and take it to Bob if it needs a rule change")
