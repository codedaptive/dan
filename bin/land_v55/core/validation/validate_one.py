# validate_one: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validate_one(team: Team, a: dict, C: str) -> dict:
    res = check_at(team, a, C, "validation", disk_check if not a.get("local") else None)
    if not a.get("local") and int(a.get("slow_ms", 0)) and res["result"] in ("pass", "fail"):
        try:
            slow_report(team, a, C)
        except Exception as ex:  # A survey must not lose the validation result.
            res["slow_report_error"] = f"{type(ex).__name__}: {ex}"
    tests = validation_test_rows(team, a, C, res)
    row = {"time": res["time"], "commit": C, "result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    row.update({key: res[key] for key in ("detail", "disk", "slow_report_error") if key in res})
    if not team.lab:
        row["v54"] = True
    with (team.dir / "validation-results.jsonl").open("a") as file:
        file.write(json.dumps(row) + "\n")
    if res["result"] in ("error", "toolchain"):
        msg = f"validation could not run on {C[:10]}: {res.get('detail', res['result'])}"
        team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
        tell_bob(team, f"codeteam {team.manifest.stem}: validation check not run", msg)
    else:
        apply_validation_findings(team, C, tests, row["time"], blame=bisect_blame(team, a, row))
    return row
