# cmd_validate_suite: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_validate_suite(team: Team, a) -> None:
    """Run the repo's integration (RIT) and validation folders side by side: SPEC-tatertot-stage6 6.3, the RITs and the
    drive, not each zone's own tests. With --only, run just the named steps (a load failure's rerun alone,
    rerun_alone; SPEC v5.5 Stage 7 step 5, creator #7311); exit 1 before running anything when a name matches no
    step."""
    tree = Path.cwd()
    integration = team.c("integration_tests", "tests/integration")
    validation = team.c("validation_tests", "tests/validation")
    steps = folder_at_once(tree, integration, "integration") + folder_at_once(tree, validation, "validation")
    if only := getattr(a, "only", None):
        if missing := [name for name in only if name not in {step[0] for step in steps}]:
            print(f"validate-suite: no step named {', '.join(missing)}")
            sys.exit(1)
        steps = [step for step in steps if step[0] in only]
    if not steps:
        print(f"validate-suite: nothing selected: no .py or .sh script in {integration} or {validation}")
        sys.exit(8)
    window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
    ok = run_with_heartbeat(tree, steps, team_env(team, "validation"), window / 4, threading.Event())
    sys.exit(0 if ok else 1)
