"""g7_check_step: G7's check slot step, one g7-check over the folders the landing reaches (a step per folder for a
make-only team)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_check_step(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]] | None:
    """None when the team has no check slot (check_slot_command). The folders are the distinct folders of zones'
    team.zones entries, in zone order; no folder: []. Every step runs `codeteam-land <manifest> g7-check
    <zone>=<folder> ...` (cmd_g7_check) with the slot's command pinned as ZONE_CHECK_CMD. With a slot command: one
    step over every folder, `compile <zone>, ... (<folder>, ...)` naming every zone that holds a folder, one word per
    zone and folder it holds. With an empty one (a make-only team, whose make check takes no folders): a step per
    folder, `compile <zone>, ... (<folder>)` naming the zones holding it, a word for each."""
    check_cmd = host.check_slot_command(team, tree)
    if check_cmd is None:
        return None
    pairs = list(dict.fromkeys((zone, folder) for zone in zones for folder in team.zones.get(zone, [])))
    groups = [pairs] if check_cmd else [[pair for pair in pairs if pair[1] == folder]
                                        for folder in dict.fromkeys(folder for _, folder in pairs)]
    return [_step(team, check_cmd, group) for group in groups if group]


def _step(team: Team, check_cmd: str, pairs: list[tuple[str, str]]) -> tuple[str, str]:
    """The labelled g7-check step over pairs' (zone, folder) words."""
    names = ", ".join(dict.fromkeys(zone for zone, _ in pairs))
    label = f"compile {names} ({', '.join(dict.fromkeys(folder for _, folder in pairs))})"
    words = [str(host.HERE / "codeteam-land"), str(team.manifest), "g7-check", *(f"{z}={f}" for z, f in pairs)]
    # ZONE_CHECK=1 undoes team_env's ZONE_CHECK=0 for a team check that calls zone-tool check (make zone-check), which
    # skips on 0; the command is pinned so a value inherited from the shell that runs the step cannot select another.
    return label, f"ZONE_CHECK=1 ZONE_CHECK_CMD={host.shlex.quote(check_cmd)} {host.shlex.join(words)}"
