from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zit_slow_tests(team: Team, folder: Path, zone: str, results: list[dict]) -> None:
    """Flag a zone's ZIT run whose test steps ran over the limit (R-35; production D463's slow_tests_flag): log the
    flag with the zone's commit (@- in folder, "unknown" when jj cannot say) and report it through report_slow_tests
    as source G4, whose REQUEST asks for the fix in the zone's next squash (slow_squash_request). Under the limit:
    nothing. A flag, never a hold: any other error is logged and nothing raises."""
    try:
        flag = host.slow_tests_flag(host.stage2_record(results))
        if flag is None:
            return
        try:
            commit = host.codeteam_jj.resolve_revision(folder, "@-", config=host.jj_config(team))[1]
        except Exception:
            commit = "unknown"
        team.log({"time": host.now(), "zit": f"zone/{zone}", "commit": commit, "slow_tests": flag})
        host.report_slow_tests(team, flag, f"zit zone/{zone}", "G4", {"wo": f"zone/{zone}", "stage": "G4",
                                                                       "commit": commit},
                               request=host.slow_squash_request)
    except Exception as ex:
        team.log({"time": host.now(), "zit": f"zone/{zone}", "slow_tests_error": f"{type(ex).__name__}: {ex}"})
