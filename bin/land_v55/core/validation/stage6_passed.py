# stage6_passed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage6_passed(rows: list[dict], C: str) -> bool:
    row = next((row for row in reversed(rows) if row["commit"] == C), None)
    return row is not None and row["result"] == "pass" and all(test["result"] == "pass" for test in row["tests"])
