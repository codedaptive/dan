# recheck_one: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_one(team: Team, rows: list[dict]) -> dict:
    """Recheck a batch of pending rows once, at the newest row's landing commit, running integration tests only after
    compilation passes. A pending move row comes alone and is rechecked as its own row; any other batch is rechecked
    as one row with the unions of its rows' zones, files, overlapping work orders and sets (batch_row, D553).

    A recheck whose checkout fails leaves every row pending and is tried again; its first failure is recorded on the
    newest row and told once (codeteam-jj #4022, D371: a recheck that ran nothing is not done). Move rechecks also
    stay pending on findings errors, so under v5.4 Stage 6 cannot bypass the move's outcome; ordinary rechecks complete on those.
    Test steps whose run intervals' union (waits excluded) is over the limit are flagged on the result, pass or fail;
    the flag opens a follow-up only when a work order the recheck covers had Stage 2 tests over the limit, else the
    orchestrator's NOTE says it was load (recheck_slow_report); the recheck goes on (R-26, D564, D566). Every row
    completes with the result's time.
    """
    row = rows[0] if rows[0].get("move") else batch_row(rows)
    result = recheck_at(itest_lock(team.dir), lambda: itest_checkout(team, row["M"]),
                        lambda tree: recheck_result(team, tree, row), CheckoutFailed,
                        lambda ex: integration_result(row, [], now()) | {"checkout": "failed", "error": ex.error,
                                                                         "set": row.get("set") or [row["wo"]]})
    if result.get("checkout") == "failed":
        if recheck_checkout_notice(team, rows[-1], result):
            with (team.dir / "integration-results.jsonl").open("a") as file:
                file.write(json.dumps(result) + "\n")
        return result
    with (team.dir / "integration-results.jsonl").open("a") as file:
        file.write(json.dumps(result) + "\n")
    recheck_slow_report(team, SimpleNamespace(**globals()), result.get("slow_tests"), row)
    owner = recheck_owner(rows, row, lambda name: step_zone(name, is_test_step, lambda n: step_owner(team, n)),
                          lambda wo: landed_rec(team, wo), lambda name: validation_zone(team, name))
    try:
        apply_recheck_findings(team, row, owner, result["tests"], result["time"])
    except Exception as ex:
        team.log({"time": now(), "wos": row.get("batch") or [row["wo"]],
                  "recheck_findings_error": f"{type(ex).__name__}: {ex}"})
        if row.get("move"):
            return result
    for each in rows:
        complete_recheck(team, each, result["time"])
    return result
