# recheck_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_steps(team: Team, tree: Path, zones: Iterable[str], files: Iterable[str] = (),
                  step_zones: dict[str, str] | None = None) -> tuple[list, list]:
    zones = list(zones)
    compile = [step for step in compile_steps(team, tree, zones) if step[0] != "repo gates"]
    if runs_ccjin(team):
        return compile, ccjin_g7_steps(team, tree, zones, list(files))[0]
    by_command = {}

    def noted(team, tree, zone, *args, **kwargs):
        steps = zone_tests(team, tree, zone, *args, **kwargs)
        for _, command in steps:
            by_command.setdefault(command, zone)
        return steps
    tests = zone_steps(team, tree, zones, files, in_scope=in_scope, zone_tests=noted, test_folders=test_folders,
                       rit_roots=rit_roots, lane_rec=lane_rec, lane_test_key=lane_test_key,
                       repo_integration_steps=repo_integration_steps, zone_tool=str(HERE / "zone-tool"),
                       test_template=TEST_TEMPLATE)
    if step_zones is not None:
        step_zones.update((name, by_command[command]) for name, command in tests if command in by_command)
    return compile, tests
