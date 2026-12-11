"""check_slot_steps: the check slot's steps for the zones a change reaches, one per folder, for compile_steps."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_slot_steps(team: Team, tree: str | Path, zones: Iterable[str]) -> list[tuple[str, str]] | None:
    """One `zone-tool check` step per distinct folder of each zone in zones (zone_check_steps), pinned to the slot's
    command (check_slot_command); None when the team has no check slot."""
    check_cmd = host.check_slot_command(team, tree)
    if check_cmd is None:
        return None
    return host.zone_check_steps(team.zones, zones, str(host.HERE / "zone-tool"), check_cmd)
