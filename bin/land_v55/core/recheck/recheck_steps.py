# recheck_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_steps(team: Team, tree: Path, zones: Iterable[str], files: Iterable[str] = ()) -> tuple[list, list]:
    # Repo gates compare to the moving integration branch, not this recheck's fixed M. files: what the landings changed
    # (the row's, written at Stage 4, or a batch's union of its rows'); the integration steps follow them as Stage 2's
    # do (share's zone_steps, called with the same arguments).
    zones = list(zones)
    return ([step for step in compile_steps(team, tree, zones) if step[0] != "repo gates"],
            zone_steps(team, tree, zones, files, in_scope=in_scope, zone_tests=zone_tests,
                       test_folders=test_folders, rit_roots=rit_roots, lane_rec=lane_rec, lane_test_key=lane_test_key,
                       repo_integration_steps=repo_integration_steps, zone_tool=str(HERE / "zone-tool"),
                       test_template=TEST_TEMPLATE))
