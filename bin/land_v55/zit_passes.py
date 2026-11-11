from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zit_passes(team: Team, folder: Path, zone: str) -> bool:
    """The zone's integration steps, run in its folder through the build queue as class post; none is a pass."""
    steps = host.zone_tests(team, folder, zone, "post", group="integration")
    if not steps:
        print(f"zit {zone}: no zone integration tests")
        return True
    ok, lines = host.run_steps(folder, steps, host.team_env(team, "integration"))
    for line in lines:
        print(line)
    return ok
