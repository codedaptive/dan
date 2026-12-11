# recheck_result: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_result(team: Team, tree: Path, row: dict) -> dict:
    """A recheck's result at its landing commit: the compile batch, then the integration tests only when every
    compile step passed or was skipped; its logs kept; R-26's slow-tests flag on it when its test steps ran over the
    limit. An integration step that selected no check for a zone holding a test file at M fails (no_check_judge); the
    tree is a git checkout of M, so its files are git's. On a team that runs ccjin, its step's exit stands as the
    tests' result and no step is judged."""
    step_zones = {}
    compile, tests = recheck_steps(team, tree, row["zones"], row.get("files", []), step_zones)
    env = team_env(team, "integration")
    results = step_results(tree, compile, env, concurrent=False, keep_text=True, group="compile")
    if not any(step_failed(result["outcome"]) for result in results):
        judge = None if runs_ccjin(team) else no_check_judge(
            team, step_zones.get, lambda: [f for f in git(tree, "ls-files", "-z").stdout.split("\0") if f])
        results.extend(step_results(tree, tests, env, keep_text=True, group="integration", on_result=judge))
    keep_recheck_logs(team, row["M"], results)
    result = integration_result(row, results, now())
    flag = slow_tests_flag(result["tests"])
    if flag:
        result["slow_tests"] = flag
    return result
