"""g7_check_step: G7's check slot step, one check over the folders the landing reaches (a step per folder for a make-only team)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_check_step(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]] | None:
    """None when the team has no check slot (check_slot_command). The folders are the distinct folders of zones'
    team.zones entries, in zone order. No folder, or two or more with an empty slot command (a make-only team): zone_check_steps'
    steps, one per folder. One folder: zone_check_steps' step, labelled `compile <zone>, ... (<folder>)` with every
    zone holding it. Two or more: one step, `compile <zone>, ... (<folder>, ...)` naming every zone that holds a
    folder, whose command runs `codeteam-land <manifest> g7-check <zone>=<folder> ...` (one word per zone and
    folder it holds) with the slot's command pinned, so one check covers them all (cmd_g7_check)."""
    check_cmd = host.check_slot_command(team, tree)
    if check_cmd is None:
        return None
    zones = list(zones)
    pairs = list(dict.fromkeys((zone, folder) for zone in zones for folder in team.zones.get(zone, [])))
    folders = list(dict.fromkeys(folder for _, folder in pairs))
    steps = host.zone_check_steps(team.zones, zones, str(host.HERE / "zone-tool"), check_cmd)
    if not folders or (len(folders) > 1 and not check_cmd):
        return steps
    names = ", ".join(dict.fromkeys(zone for zone, _ in pairs))
    label = f"compile {names} ({', '.join(folders)})"
    if len(folders) == 1:
        return [(label, steps[0][1])]
    words = [str(host.HERE / "codeteam-land"), str(team.manifest), "g7-check",
             *(f"{zone}={folder}" for zone, folder in pairs)]
    # Enable checks despite team_env's test default and pin the command so inherited values cannot select it.
    return [(label, f"ZONE_CHECK=1 ZONE_CHECK_CMD={host.shlex.quote(check_cmd)} {host.shlex.join(words)}")]
