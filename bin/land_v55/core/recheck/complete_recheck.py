# complete_recheck: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def complete_recheck(team: Team, row: dict, when: str) -> None:
    try:
        with Lock(team):
            _mark_recheck_done_unlocked(team, read_recheck(team).index(row), when)
            if not row.get("move"):
                # Landing already closed --fixes; register the set for Nagatha only once its recheck is settled.
                after_landing(team, [{key: value for key, value in landed_rec(team, wo).items() if key != "fixes"}
                                     for wo in row.get("set") or [row["wo"]]])
    except Exception as ex:
        team.log({"time": now(), "wos": [row["wo"]], "recheck_bookkeeping_error": f"{type(ex).__name__}: {ex}"})
