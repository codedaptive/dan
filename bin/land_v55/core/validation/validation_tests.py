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


def team_validation_tests(res: dict, open_names: list[str]) -> list[dict]:
    """A team's suite names failing zones or modules, or else failing test files (vitest's summary); a pass also clears
    its open test names."""
    suite = {"name": "suite", "result": res["result"], "seconds": res.get("seconds")}
    if res["result"] == "pass":
        return [suite, *({"name": name, "result": "pass", "seconds": None} for name in open_names)]
    failed = re.findall(r"(?:^|[|\n])\s*FAILED (?:ZONES|MODULES):([^|\n]*)", res.get("tail", ""))
    if res["result"] in ("fail", "hung") and failed:
        names = list(dict.fromkeys(failed[-1].split()))
        tests = [{"name": name, "result": "fail", "seconds": None} for name in names]
        tests.extend({"name": name, "result": "pass", "seconds": None} for name in open_names if name not in names)
        if res["result"] == "hung":
            tests.append(suite)
        return tests
    return file_test_rows(res, open_names) or [suite]
