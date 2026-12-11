# stage6_passed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage6_passed(rows: list[dict], C: str) -> bool:
    """Whether C's newest validation row passed with every test passing; a load failure ("load") never holds it (SPEC
    v5.5 Stage 7 step 5, creator #7311)."""
    row = next((row for row in reversed(rows) if row["commit"] == C), None)
    return row is not None and row["result"] == "pass" and all(test["result"] in ("pass", "load")
                                                                for test in row["tests"])
