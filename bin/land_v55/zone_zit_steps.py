from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_zit_steps(team: Team, folder: Path, zone: str) -> list[tuple[str, str]]:
    """A named zone's G4 steps. With CODETEAM_KINDS_BY_NAME on, a lane with no `test` command of its own that owns
    test files in none of its integration roots (loose_owned_tests, judged by zone-tool's integration plan) gets the
    root run, as Stage 2's unit_record_steps builds it: `zone-test-one DIR=.` with CODETEAM_KINDS_BY_NAME=1 and its
    CODETEAM_OWNS, so zone-tool runs each owned test in the integration group, file globs and integration_module
    markers included. Otherwise zone_tests' integration steps."""
    if (host.kinds_by_name(getattr(team, "m", {}).get("env", {})) and not host.lane_rec(team, zone).get("test")
            and host.loose_owned_tests(host.Path(folder), team.zones.get(zone, []),
                                       host.test_folders(team, folder, zone, "integration"),
                                       host.unit_plan("integration"))):
        cmd = (team.c("test", host.TEST_TEMPLATE).replace("{dir}", ".")
               .replace("{zone}", host.shlex.quote(zone)).replace("{cls}", "post"))
        owns = host.shlex.quote(host.lane_owns_join(team, zone))
        return [(f"tests {zone} (.)", f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} {cmd}")]
    return host.zone_tests(team, folder, zone, "post", group="integration")
