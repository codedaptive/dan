# no_check_judge: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def no_check_judge(team: Team, zone_of: Callable[[str], str | None], files: Callable[[], list[str]],
                   then: Callable[[dict], None] | None = None) -> Callable[[dict], None]:
    """An on_result for step_results that judges a step which selected no check (step_outcome's SKIPPED) by the zone
    it tests (SPEC-build-job-exit §3 item 4): when that zone holds an integration test file (zone_integration_tests),
    its tests ran under no check, so the step is a FAIL, its tail ending with a line naming the zone and its first
    integration test file in path order. A step for a zone with no integration test file (unit or validation tests
    only, or none), or one zone_of (step name -> zone) gives no zone, stays SKIPPED.
    files gives the tested tree's paths; it is read once, at the first SKIPPED step with a zone. step_results hands
    on_result the result it returns, so run_steps and the stage records read the judged outcome. Each result then
    goes to then, when given."""
    listed: list[str] | None = None

    def judge(result: dict) -> None:
        nonlocal listed
        zone = zone_of(result["name"])
        if zone is not None and result["outcome"] == "SKIPPED":
            listed = files() if listed is None else listed
            if tests := zone_integration_tests(team, zone, listed):
                result["outcome"] = "FAIL"
                result["tail"] = [*result["tail"], f"{zone} holds test file {tests[0]} and its step selected no "
                                                   "check: the zone needs a zone check for its tests"]
        if then is not None:
            then(result)
    return judge
