# ccjin_validation_runs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ccjin_validation_runs(team: Team, a: dict, C: str, ccjin: str) -> dict | str:
    """G9's ccjin runs in tier a's clone, checked out at C (SPEC-tatertot-stage5 §2 G9), with the team env and the
    tier's remote_env as land-check has them: `ccjin run --level validation`, path-less, when `ccjin status --level
    validation --json` there lists a check or a problem (ccjin_has_checks, path None), then `ccjin run <id>...` for
    every check `ccjin proven C --json` (ccjin_proven) calls unproven or disputed. Returns {"validation": its exit code,
    or "no checks" when it was not called, "rerun": the ids, "rerun_exit": that run's exit code, or None with no id}.
    Returns a line instead when an answer cannot be read: status's could-not-start line, with nothing run; or proven's
    could-not-read line, with no rerun, since the checks left unproven or disputed are then unknown. Each run's output
    is appended to land-check's log of C, where a failure's lines are read from (kept_failure_lines)."""
    clone = Path(a["path"])
    env = dict(team_env(team, "validation"), **a.get("remote_env", {}))

    def ccjin_run(*args: str) -> int:
        with (Path.home() / "land-check-logs" / f"{C}.log").open("a") as log:
            return subprocess.run([ccjin, "run", *args], cwd=clone, env=env, stdout=log,
                                  stderr=subprocess.STDOUT).returncode

    checks = ccjin_has_checks(ccjin, "validation", None, clone, env)
    if isinstance(checks, str):
        return checks
    validation = ccjin_run("--level", "validation") if checks else "no checks"
    proven = ccjin_proven(team, C, clone)
    if "error" in proven:
        return proven["error"]
    rerun = [check["check"] for check in proven["checks"] if check["verdict"] in ("unproven", "disputed")]
    return {"validation": validation, "rerun": rerun, "rerun_exit": ccjin_run(*rerun) if rerun else None}
