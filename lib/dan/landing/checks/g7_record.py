from dan.failures.integration import step_failed


def g7_record(rec: dict, results: list[dict], merge: bool) -> None:
    steps = []
    for result in results:
        entry = {"step": result["name"], "outcome": result["outcome"]}
        for key in ("records", "records_missing", "records_error", "refused", "pre_test_stop"):
            if key in result:
                entry[key] = result[key]
        steps.append(entry)
    if merge:
        entries = {s["step"]: s for s in rec.get("g7_result", {}).get("steps", [])}
        entries.update((s["step"], s) for s in steps)
        steps = [entries[s["step"]] for s in rec["g7"] if s["step"] in entries]
    _summarize(rec, steps)


def _summarize(rec: dict, steps: list[dict]) -> None:
    reasons = {r["step"]: r["reason"] for r in rec.pop("g7_refused", [])}
    failed = []
    failures = []
    for step in steps:
        name = step["step"]
        if not step_failed(step["outcome"]):
            continue
        failed.append(name)
        if step["outcome"] == "REFUSED":
            rec.setdefault("g7_refused", []).append({"step": name, "reason": step.pop("refused", reasons.get(name))})
        elif "pre_test_stop" in step:
            rec.setdefault("g7_refused", []).append({"step": name, "reason": step["pre_test_stop"]})
        else:
            failures.append({"step": name, "check": None, "tests": []})
    rec["g7_result"] = {"steps": steps, "passed": sum(s["outcome"] == "PASS" for s in steps),
                        "failed": len(failed)}
    if len(steps) != len(rec["g7"]):
        rec.pop("g7_failed", None)
        rec.pop("g7_failures", None)
        if failures:
            rec["g7_failures"] = failures
        return
    rec["g7_failed"] = failed
    rec["g7_failures"] = failures
