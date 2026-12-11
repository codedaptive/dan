# unit_record_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unit_record_steps(team: Team, tree: Path, zone: str, files: Iterable[str], cls: str) -> list[tuple[str, str]]:
    """The steps that make the records unit_step_keys looks for (D495): the root run (root_run_step) when that is the
    evidence (D507), else the zone's unit steps, at class cls. The switch-on refusal prints their commands at class dev,
    one per line; a set member with no record at its own tip runs them on the set's merged tips at class land (D547).
    Each carries CODETEAM_KINDS_BY_NAME=1: a session started before the switch lacks it and would make a record under
    another key (Orc-Moot #4475, D514); a queued job takes the submitter's environment. They carry CODETEAM_OWNS too: a
    session keeps the owns it was launched with, and after a manifest owns change its record would name the old ones
    (Orc-Codeteam-jj #4499, D519). On a team that runs ccjin, zone_tests' ccjin step alone, or none when the lane
    names no unit check."""
    files = list(files)
    if runs_ccjin(team):
        return zone_tests(team, tree, zone, cls, files=files)
    if not lane_rec(team, zone).get("test") and unit_folders(team, tree, zone, files) == ["."]:
        return [root_run_step(team, zone, cls)]
    owns = shlex.quote(lane_owns_join(team, zone))
    return [(name, f"CODETEAM_KINDS_BY_NAME=1 CODETEAM_OWNS={owns} {cmd}")
            for name, cmd in zone_tests(team, tree, zone, cls, files=files)]
