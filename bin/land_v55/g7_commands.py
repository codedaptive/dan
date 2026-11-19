from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Stage 2 runs its integration steps with both set in the environment (D360); a printed command exports them itself,
# so every part of a compound command (a RIT step's `export ...; make ...`) sees them: an assignment prefixed onto
# `export` binds to that builtin only in bash and zsh.
_ENV = "export GROUP=integration CODETEAM_TEST_GROUP=integration; "
# A refused check is a G7 failure (SPEC v5.5 §8 step 3, S-54): its finding's <path>:<line> picks the squash that goes
# back, the same attribution as a failing test's. A check that could not run names no line and says nothing about the
# code, so it sends no squash back: the verdict waits for the orchestrator (lead's ruling from S-54).
_CHECK_GUIDE = ("G7: a failing check step prints each finding as <path>:<line> ...; give each such line to "
                "land-verdict fail as a --failure; a check step that prints \"the check could not run:\" names no "
                "code: hold the verdict and tell the orchestrator")


def g7_commands(team: Team, folder: Path, base: str, paths: list[str]) -> list[dict]:
    """The commands G7 runs for a landing that reaches `paths`, printed for Nagatha and returned as
    [{"step", "command"}]. The zones are production's reach from base; the check slot's steps for them come first
    (check_slot_steps; none when [land] check is "" or the team has no slot), then the integration test steps,
    production's zone_steps with the arguments Stage 2's check_integration gives it. Each command starts by exporting
    GROUP=integration and CODETEAM_TEST_GROUP=integration, so every part of a compound command sees them; when there
    are check steps, one more line says how to give their findings to land-verdict fail, and that a check step that
    could not run names no code, so the verdict is held and the orchestrator told. No paths, or no steps: one line
    that no integration tests reach, and []."""
    checks, steps = [], []
    if paths:
        zones = host.reach(team, folder, paths, base=base)
        # [land] check = "" turns the check slot off, as it does in compile_steps.
        checks = [] if team.c("check", None) == "" else (host.check_slot_steps(team, folder, zones) or [])
        steps = checks + host.zone_steps(team, folder, zones, paths, in_scope=host.in_scope,
                                         zone_tests=host.zone_tests, test_folders=host.test_folders,
                                         rit_roots=host.rit_roots, lane_rec=host.lane_rec,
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
    if checks:
        print(_CHECK_GUIDE)
    return commands
