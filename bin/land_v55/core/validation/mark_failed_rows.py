# mark_failed_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def mark_failed_rows(tests: list[dict], failing: list[str], log: str) -> None:
    """Every fail or hung row names the kept log, and the run's failing tests when it names none of its own."""
    for test in tests:
        if test["result"] in ("fail", "hung"):
            test["log"] = log
            if failing:
                test.setdefault("failing", failing)
