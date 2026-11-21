# last_validated: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def last_validated(rows: list[dict]) -> str | None:
    return next((row["commit"] for row in reversed(rows) if row["result"] in ("pass", "fail", "hung")), None)
