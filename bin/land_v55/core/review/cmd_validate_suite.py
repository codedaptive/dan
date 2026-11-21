# cmd_validate_suite: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_validate_suite(team: Team, a) -> None:
    """Run zone and repo validation tests at class full, without a separate compile batch."""
    tree = Path.cwd()
    steps = [step for zone in sorted(team.zones)
             for step in zone_tests(team, tree, zone, "full", group="validation")]
    steps.extend(repo_test_steps(tree, team.c("validation_tests", "tests/validation"), "validation", "full",
                                 str(HERE / "zone-tool")))
    window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
    ok = run_with_heartbeat(tree, steps, team_env(team, "validation"), window / 4, threading.Event())
    sys.exit(0 if ok else 1)
