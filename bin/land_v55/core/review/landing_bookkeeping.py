# landing_bookkeeping: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_bookkeeping(team: Team, recs: list[dict], rows: list[dict]) -> None:
    for rec, row in zip(recs, rows):
        member_bookkeeping(team, rec, row)
    if not rows[0]["recheck"]:
        try:
            # Register every member before feature completion can start a review round.
            after_landing(team, recs)
        except Exception as ex:
            team.log({"time": now(), "after_landing_error": f"{type(ex).__name__}: {ex}"})
