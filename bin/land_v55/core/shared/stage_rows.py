# stage_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage_rows(team: Team, rows: list[dict], T: str | None) -> list[dict]:
    return rows if T is None else [row for row in rows if row.get("v54") is True]
