# unit_step_keys: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unit_step_keys(team: Team, tree: Path, zone: str, files: Iterable[str] = ()) -> list[str] | None:
    if runs_ccjin(team):
        try:
            return zone_check_ids(team, tree, zone, "unit") or None
        except ValueError:
            return None
    if lane_rec(team, zone).get("test"):
        return [lane_test_key(zone, "unit")]
    keys = []
    env = team_env(team, "unit")
    if kinds_by_name(getattr(team, "m", {}).get("env", {})):
        env["CODETEAM_OWNS"] = lane_owns_join(team, zone)
    for folder in unit_folders(team, tree, zone, files):
        result = subprocess.run(
            ["make", "--no-print-directory", "-s",
             *next((["-f", name] for name in ("GNUmakefile", "makefile", "Makefile") if (tree / name).is_file()), []),
             "-f", "-", f"DIR={folder}", "codeteam-unit-key"], cwd=tree, capture_output=True, text=True,
            input="codeteam-unit-key:\n\t@$(info CODETEAM-UNIT-KEY=$(strip $(ZONE_TEST_ONE_KEY))):\n",
            env=env)
        key = next((line.removeprefix("CODETEAM-UNIT-KEY=") for line in result.stdout.splitlines()
                    if line.startswith("CODETEAM-UNIT-KEY=")), "")
        if result.returncode or not key:
            return None
        keys.append(key)
    return keys
