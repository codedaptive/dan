# validate_one: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validate_one(team: Team, a: dict, C: str) -> dict:
    """Validate C on tier a and record the row. Only a check that ran and failed is a finding (SPEC v5.5 §10 step
    4): a run that ended "broken", or, when ccjin did not judge it, "fail" or "hung" with no failing test named other
    than "suite", is run once more, whole, and the rerun's row is the one handled (_validate_one_row). When the rerun
    ends that way too, the row is "broken" with its detail, written, and reported to creator in one NOTE; it is never
    sorted, filed or bisected, and never counts as passed. A failed run's tests are sorted first (sort_failures; SPEC v5.5 Stage 7 step 5,
    creator #7311): load failures are recorded as "load", never filed, and a run whose every failure is one counts as
    passed; only the other tests go to the findings, and an open finding of a load-failed test is left as it is. The
    row is written on every run; the broken NOTE, and the could-not-run NOTE and tell_bob, go out only when the last
    row for C differs in result or detail, so a repeat of that row is recorded without them."""
    row = _validate_one_row(team, a, C)
    if row["result"] in ("fail", "hung"):
        sort_failures(team, a, C, row)
    last = next((earlier for earlier in reversed(validation_rows(team)) if earlier.get("commit") == C), {})
    repeat = (last.get("result"), last.get("detail")) == (row["result"], row.get("detail"))
    with (team.dir / "validation-results.jsonl").open("a") as file:
        file.write(json.dumps(row) + "\n")
    if row["result"] == "broken":
        if not repeat:
            team.notify("creator", "NOTE", f"codeteam {team.manifest.stem}: validation of {C[:10]} ended broken "
                                           f"({row['detail']}); it was rerun once and is not filed as a finding")
    elif row["result"] in ("error", "toolchain"):
        if not repeat:
            msg = f"validation could not run on {C[:10]}: {row.get('detail', row['result'])}"
            team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
            tell_bob(team, f"codeteam {team.manifest.stem}: validation check not run", msg)
    else:
        apply_validation_findings(team, C, [test for test in row["tests"] if test["result"] != "load"], row["time"],
                                  blame=bisect_blame(team, a, row))
    return row


def _validate_one_row(team: Team, a: dict, C: str) -> dict:
    """C's validation row, unwritten: the run, and a rerun when the first found no check that ran and failed. A ccjin
    team (runs_ccjin) validates through ccjin_validate; on a local tier its ccjin runs, which the row carries under
    "ccjin" (SPEC-tatertot-stage5 §2 G9), and on a remote tier the tier's own suite, with no "ccjin" key."""
    def run() -> tuple[dict, list[dict], bool]:
        res = (ccjin_validate(team, a, C) if runs_ccjin(team)
               else check_at(team, a, C, "validation", disk_check if not a.get("local") else None))
        tests = validation_test_rows(team, a, C, res)
        # A run ccjin judged ("ccjin" in res) failed only when a check exited 1: a finding even when it names no test.
        broken = res["result"] == "broken" or ("ccjin" not in res and res["result"] in ("fail", "hung")
                                               and not failing_names(tests) - {"suite"})
        return res, tests, broken

    res, tests, broken = run()
    if broken:
        res, tests, broken = run()
    if not a.get("local") and int(a.get("slow_ms", 0)) and res["result"] in ("pass", "fail"):
        try:
            slow_report(team, a, C)
        except Exception as ex:  # A survey must not lose the validation result.
            res["slow_report_error"] = f"{type(ex).__name__}: {ex}"
    row = {"time": res["time"], "commit": C, "result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    row.update({key: res[key] for key in ("detail", "disk", "slow_report_error", "ccjin") if key in res})
    if broken:
        detail = res.get("detail", f"the run ended {res['result']} naming no failing test")
        row |= {"result": "broken", "detail": detail}
    if not team.lab:
        row["v54"] = True
    return row
