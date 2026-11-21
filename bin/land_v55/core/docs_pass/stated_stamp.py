# stated_stamp: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stated_stamp(team: Team, row: dict, rec: dict) -> dict | None:
    prev = row["range"].split("..")[0]
    docs = stated_stamp_docs(team, row, rec, prev)
    if docs is None:
        return None
    subjects = out(team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines() if rec.get("tip") else []
    zdocs = zone_docs(team, team.repo, row.get("zone", ""))
    wo = row["wos"][0]
    return {"time": row["time"], "wo": wo, "zone": row.get("zone"), "hash": row["hash"], "docs": docs,
            "together": zdocs if any(file in docs for file in zdocs) else [],
            "entry": subjects[-1] if subjects else wo, "late": True}
