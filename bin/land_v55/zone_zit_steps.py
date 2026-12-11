from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_zit_steps(team: Team, folder: Path, zone: str) -> list[tuple[str, str]]:
    """A named zone's G4 steps. With CODETEAM_KINDS_BY_NAME on, a lane with no `test` command of its own that owns
    test files in none of its integration roots (loose_owned_tests) gets the root run at class post (root_run_step),
    so zone-tool runs each owned test in the integration group, integration_module markers included. A loose file
    counts when zone-tool's integration plan lists a run for it and its folder kind (folder_kind) is not unit or
    validation: those are no ZITs, while an unnamed pytest file is left to the run's probe. Otherwise zone_tests'
    integration steps. On a team that runs ccjin, zone_tests' ccjin step over the lane's jin_checks.zone ids alone."""
    if host.runs_ccjin(team):
        return host.zone_tests(team, folder, zone, "post", group="integration")
    if not host.kinds_by_name(getattr(team, "m", {}).get("env", {})) or host.lane_rec(team, zone).get("test"):
        return host.zone_tests(team, folder, zone, "post", group="integration")
    plan = host.unit_plan("integration")
    if host.loose_owned_tests(host.Path(folder), team.zones.get(zone, []),
                              host.test_folders(team, folder, zone, "integration"),
                              lambda path, rel: host.folder_kind(rel) not in ("unit", "validation")
                              and plan(path, rel)):
        return [host.root_run_step(team, zone, "post")]
    return host.zone_tests(team, folder, zone, "post", group="integration")
