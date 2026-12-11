# current_units: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def current_units(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> bool:
    if runs_ccjin(team):
        return ccjin_units_proven(team, tree, zone)
    keys = unit_step_keys(team, tree, zone, files)
    if keys is None:
        return False
    commit = out(tree, "rev-parse", "HEAD")
    return units_pass(commit_record(tree, commit, key) for key in keys)
