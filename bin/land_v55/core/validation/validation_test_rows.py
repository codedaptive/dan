# validation_test_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def mark_failed_rows(tests: list[dict], failing: list[str], log: str) -> None:
    """Every fail or hung row names the kept log, and the run's failing tests when it names none of its own."""
    for test in tests:
        if test["result"] in ("fail", "hung"):
            test["log"] = log
            if failing:
                test.setdefault("failing", failing)


def validation_test_rows(team: Team, a: dict, C: str, res: dict) -> list[dict]:
    if res["result"] not in ("pass", "fail", "hung"):
        return []
    steps_log = None
    if a.get("local") and a.get("steps"):
        log = Path.home() / "land-check-logs" / f"{C}.log"
        steps_log = log.read_text() if log.exists() else ""
    failing = []
    if steps_log is None and res["result"] in ("fail", "hung"):
        lines = kept_failure_lines(a, C)
        res = dict(res, tail=res.get("tail", "") + "\n" + lines)
        failing = failing_test_names(lines)[:20]
    tests = validation_tests(res, steps_log,
                             list(dict.fromkeys(fix["test"] for fix in all_findings(team)
                                                if fix["state"] == "open" and fix.get("by") == "validation")))
    mark_failed_rows(tests, failing, validation_log(a, C))
    return tests
