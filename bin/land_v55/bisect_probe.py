from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_probe(team: Team, a: dict, c: str) -> tuple[dict, set[str]]:
    """One validation run at c for a bisect, and one more on c when it ends "broken" or "unproven" (SPEC v5.5: a run
    that did not finish is run once more on the same commit). The rerun writes its own log, <c>-rerun, since
    land-check truncates <c>.log at the start of each run. The tests are read from the last run's log:
    validation_test_rows uses its commit argument only to find the log, so it is handed that run's log name. When the
    rerun ends "broken" or "unproven" too, creator gets one NOTE naming c, the result and both logs. A last run that
    fails or hangs has its failures sorted at c first, as C's are (sort_failures; SPEC v5.5 Stage 7 step 5): a load
    failure is not a failing name, and a run whose every failure is one answers "pass". Returns the last run's result
    and its failing test names."""
    disk = host.disk_check if not a.get("local") else None
    res = host.check_at(team, a, c, "validation", disk)
    log = c
    if res["result"] in host.UNFINISHED:
        first, log = res["result"], f"{c}-rerun"
        res = host.check_at(team, a, c, "validation", disk, log=log)
        if res["result"] in host.UNFINISHED:
            team.notify("creator", "NOTE",
                        f"codeteam {team.manifest.stem}: a bisect's validation run at {c[:10]} ended {first}, and its "
                        f"rerun ended {res['result']}; logs: {host.validation_log(a, c)} and "
                        f"{host.validation_log(a, log)}. Nothing is filed for it and the bisect stopped.")
    tests = host.validation_test_rows(team, a, log, res)
    if res["result"] not in ("fail", "hung"):
        return res, host.failing_names(tests)
    row = {"result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    host.sort_failures(team, a, c, row)
    return res | {"result": row["result"]}, host.failing_names(row["tests"])
