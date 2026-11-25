# root_run_step: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def root_run_step(team: Team, zone: str, cls: str) -> tuple[str, str]:
    """A path-'.' lane's root run at class cls: `zone-test-one DIR=.` from the team's test template, which runs every
    owned test once in the run's group (zone-tool test-one). Stage 2's unit records (unit_record_steps) and G4's
    integration steps (zone_zit_steps) both take it. It carries CODETEAM_KINDS_BY_NAME=1 and CODETEAM_OWNS, as every
    kinds-on step does (unit_record_steps says why)."""
    owns = shlex.quote(lane_owns_join(team, zone))
    return (f"tests {zone} (.)", f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} "
            + team.c("test", TEST_TEMPLATE).replace("{dir}", ".").replace("{zone}", shlex.quote(zone))
            .replace("{cls}", cls))
