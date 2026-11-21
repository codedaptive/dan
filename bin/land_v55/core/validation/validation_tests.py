# validation_tests: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validation_tests(res: dict, steps_log: str | None, open_names: list[str]) -> list[dict]:
    suite = {"name": "suite", "result": res["result"], "seconds": res.get("seconds")}
    if steps_log is not None:
        tests = [{"name": match[2], "result": match[1].lower(), "seconds": float(match[3])}
                 for line in steps_log.splitlines()
                 if (match := re.fullmatch(r"(PASS|FAIL|HUNG) (.+) \((\d+) s\)", line))]
        if res["result"] in ("fail", "hung") and not any(test["result"] == res["result"] for test in tests):
            tests.append(suite)
        return tests
    return team_validation_tests(res, open_names)
