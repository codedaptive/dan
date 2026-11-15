from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Stage 2 runs its integration steps with both set in the environment (D360); a printed command carries them itself.
_ENV = "GROUP=integration CODETEAM_TEST_GROUP=integration "


def g7_commands(team: Team, folder: Path, base: str, paths: list[str]) -> list[dict]:
    """The integration test commands G7 runs for a landing that reaches `paths`, printed for Nagatha and returned as
    [{"step", "command"}]. The zones are production's reach from base, and the steps production's zone_steps with the
    arguments Stage 2's check_integration gives it; each command is prefixed with GROUP=integration and
    CODETEAM_TEST_GROUP=integration. No paths, or no steps: one line that no integration tests reach, and []."""
    steps = []
    if paths:
        zones = host.reach(team, folder, paths, base=base)
        steps = host.zone_steps(team, folder, zones, paths, in_scope=host.in_scope, zone_tests=host.zone_tests,
                                test_folders=host.test_folders, rit_roots=host.rit_roots, lane_rec=host.lane_rec,
                                lane_test_key=host.lane_test_key,
                                repo_integration_steps=host.repo_integration_steps,
                                zone_tool=str(host.HERE / "zone-tool"), test_template=host.TEST_TEMPLATE)
    if not steps:
        print("G7: no integration tests reach this landing")
        return []
    commands = [{"step": name, "command": _ENV + command} for name, command in steps]
    print(f"G7: run these commands in {folder}, and only these:")
    for step in commands:
        print(f"  {step['command']}")
    return commands
