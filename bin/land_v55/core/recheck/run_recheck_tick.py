# run_recheck_tick: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def run_recheck_tick(team: Team, rows: list[dict]) -> tuple | None:
    name = f"{', '.join(row['wo'] for row in rows)} at M {rows[-1]['M'][:10]}"
    with stage_admit("Stage 5", f"recheck of {name}"):
        started = time.time()
        result = recheck_one(team, rows)
    if result.get("checkout") == "failed":
        return None                     # pending: the runner sleeps a poll before it tries again (D371)
    if rows[0].get("move") and any(row.get("move") and "done" not in row for row in read_recheck(team)):
        return None
    return started, lambda: f"Stage 5 recheck of {name}"
