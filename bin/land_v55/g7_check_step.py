"""g7_check_step: G7's check slot step, one check over every folder the landing reaches."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_check_step(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]] | None:
    """None when the team has no check slot (check_slot_command). The folders are the distinct folders of zones'
    team.zones entries, in zone order, the first zone naming a folder keeping it (as zone_check_steps). One folder or
    none: zone_check_steps' steps. Two or more: one step, `compile <zone>, ... (<folder>, ...)` naming the zones
    that keep a folder, whose command runs `codeteam-land <manifest> g7-check <zone>=<folder> ...` with the slot's
    command pinned, so one zone-tool check covers them all (cmd_g7_check)."""
    check_cmd = host.check_slot_command(team, tree)
    if check_cmd is None:
        return None
    zones = list(zones)
    owners = {}
    for zone in zones:
        for folder in team.zones.get(zone, []):
            owners.setdefault(folder, zone)
    if len(owners) < 2:
        return host.zone_check_steps(team.zones, zones, str(host.HERE / "zone-tool"), check_cmd)
    names = ", ".join(dict.fromkeys(owners.values()))
    words = [str(host.HERE / "codeteam-land"), str(team.manifest), "g7-check",
             *(f"{zone}={folder}" for folder, zone in owners.items())]
    # Enable checks despite team_env's test default and pin the command so inherited values cannot select it.
    return [(f"compile {names} ({', '.join(owners)})",
             f"ZONE_CHECK=1 ZONE_CHECK_CMD={host.shlex.quote(check_cmd)} {host.shlex.join(words)}")]
