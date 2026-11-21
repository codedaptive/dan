# cmd_validate_suite: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_validate_suite(team: Team, a) -> None:
    """Run the repo's integration (RIT) and validation folders side by side: SPEC-tatertot-stage6 6.3, the RITs and the
    drive, not each zone's own tests."""
    tree = Path.cwd()
    # Not through the build queue (`zone-tool job submit`): it runs class full one job at a time and one job per
    # worktree, which ran Stage 6's steps one after another (5,234 s at 0fb3a9bd). Each step runs in place under
    # zone-tool's hang rule instead (folder_at_once).
    steps = folder_at_once(tree, team.c("integration_tests", "tests/integration"), "integration") \
        + folder_at_once(tree, team.c("validation_tests", "tests/validation"), "validation")
    window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
    ok = run_with_heartbeat(tree, steps, team_env(team, "validation"), window / 4, threading.Event())
    sys.exit(0 if ok else 1)
