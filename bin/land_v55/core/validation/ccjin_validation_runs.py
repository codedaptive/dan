# ccjin_validation_runs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ccjin_validation_runs(team: Team, a: dict, C: str, ccjin: str) -> dict | str:
    """G9's ccjin runs in tier a's clone, checked out at C, each with the team env for its own level's test group
    (team_env) and the tier's remote_env: `ccjin run --level integration`, then `ccjin run --level validation`, each
    path-less and only when `ccjin status --level <level> --json` there lists a check or a problem (ccjin_has_checks,
    path None). ccjin answers unchanged checks from their receipts and runs the fresh, stale, failed or disputed ones;
    no check at any other level runs (SPEC-tatertot-stage5 §2 G9). Both levels' status is asked before anything runs,
    so a could-not-start line from either is returned instead, with nothing run. Returns {"integration": its exit
    code, or "no checks" when it was not called, "validation": the same}. Each run's output is appended to
    land-check's log of C, where a failure's lines are read from (kept_failure_lines)."""
    clone = Path(a["path"])
    levels = ("integration", "validation")
    # Each run carries its own level's group (SPEC-tatertot-stage5 §2 G9, "The environment"): the integration run
    # CODETEAM_TEST_GROUP=integration, the validation run =validation. An integration check gated on the integration
    # group would skip, and pass, under the validation group.
    env = {level: dict(team_env(team, level), **a.get("remote_env", {})) for level in levels}
    checks = {level: ccjin_has_checks(ccjin, level, None, clone, env[level]) for level in levels}
    if unreadable := [answer for answer in checks.values() if isinstance(answer, str)]:
        return unreadable[0]

    def ccjin_run(level: str) -> int:
        with (Path.home() / "land-check-logs" / f"{C}.log").open("a") as log:
            return subprocess.run([ccjin, "run", "--level", level], cwd=clone, env=env[level], stdout=log,
                                  stderr=subprocess.STDOUT).returncode

    return {level: ccjin_run(level) if checks[level] else "no checks" for level in levels}
