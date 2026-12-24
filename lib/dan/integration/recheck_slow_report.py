from dan.review.recheck import recheck_slow_source


def _figure(wo: str, seconds: float | None) -> str:
    return (f"{wo} combined integration tests not recorded" if seconds is None
            else f"{wo} combined integration tests {seconds / 60:.1f} min")


def _followup(team, land, flag: dict, row: dict, recs: dict, slow: list[str]) -> None:
    head, source = recheck_slow_source(row | {"wo": slow[-1]}, recs.get)
    changed = list(dict.fromkeys(file for wo in slow for file in recs[wo].get("files", [])))
    land.report_slow_tests(team, flag, head, "after-landing combined integration", source, changed)


def _load(team, land, flag: dict, row: dict, recs: dict) -> None:
    try:
        head, _ = recheck_slow_source(row, recs.get)
        figures = ", ".join(_figure(wo, rec.get("stage2_tests_s")) for wo, rec in recs.items())
        load = (f"load, not a follow-up: no work order it covers had combined integration tests over "
                f"{land.SLOW_TESTS_LIMIT_S // 60} min ({figures})")
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    land.slow_tests_note(head, "after-landing combined integration", flag, load))
    except Exception as ex:
        team.log({"time": land.now(), "slow_tests_error": f"{type(ex).__name__}: {ex}"})


def recheck_slow_report(team, land, flag: dict | None, row: dict) -> None:
    if flag is None:
        return
    recs = {wo: land.landed_rec(team, wo) or {} for wo in row.get("batch") or [row["wo"]]}
    slow = [wo for wo, rec in recs.items() if (rec.get("stage2_tests_s") or 0) > land.SLOW_TESTS_LIMIT_S]
    if slow:
        _followup(team, land, flag, row, recs, slow)
    else:
        _load(team, land, flag, row, recs)
