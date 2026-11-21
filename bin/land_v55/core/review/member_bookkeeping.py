# member_bookkeeping: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def member_bookkeeping(team: Team, rec: dict, row: dict) -> None:
    # A bookkeeping error is recorded, not a reason to undo code that has landed.
    if not (rec.get("made_by") == "codeteam-land" and rec["wo"].startswith("docs-stamp-")):
        try:
            docs_pass(team, row, rec)
        except Exception as ex:
            team.log({"time": now(), "wos": [rec["wo"]], "docs_pass_error": f"{type(ex).__name__}: {ex}"})
    if row["recheck"]:
        try:
            for fid in rec.get("fixes") or []:
                update_finding(team, fid, state="closed", fixed_by=rec["wo"], closed=now())
        except Exception as ex:
            team.log({"time": now(), "after_landing_error": f"{type(ex).__name__}: {ex}"})
    try:
        close_slow_followups(team, rec, now())
    except Exception as ex:
        team.log({"time": now(), "wos": [rec["wo"]], "slow_tests_error": f"{type(ex).__name__}: {ex}"})
