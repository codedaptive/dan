# slow_tests_flag: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def slow_tests_flag(rows: list[dict]) -> dict | None:
    """The flag when the test steps ran over SLOW_TESTS_LIMIT_S, with every test step slowest first; else None
    (R-26). Their run time is the union of their run intervals (test_run_s, D564): steps side by side count once and
    serial steps add. Takes Stage 2 rows ("step") and recheck rows ("name"). A step's build is not counted
    (step_run_seconds); a row that carries it shows it apart as "build_s" (D585)."""
    total = test_run_s(rows, is_test_step, step_run_seconds)
    if total <= SLOW_TESTS_LIMIT_S:
        return None
    tests = [(row.get("step") or row.get("name"), row) for row in rows]
    steps = [{"step": name, "run_s": round(step_run_seconds(row), 1), "queued_s": round(row.get("queued") or 0, 1)}
             | ({"build_s": round(row["build"], 1)} if "build" in row else {})
             for name, row in tests if is_test_step(name)]
    return {"total_s": round(total, 1), "limit_s": SLOW_TESTS_LIMIT_S,
            "steps": sorted(steps, key=lambda step: -step["run_s"])}
