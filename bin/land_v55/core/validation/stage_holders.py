# stage_holders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage_holders(rdir: Path, team_key: str, wos: list[str], alive: Callable[[int], bool] = stage_alive) -> list[dict]:
    """The live admissions of other processes for team_key that hold any of wos; a dead one is skipped here and
    removed at admission (stage_admit). A record from before D394 has no team and counts for every team."""
    held = []
    for path in sorted((rdir / "stages").glob("*.json")):
        try:
            row = json.loads(path.read_text())
        except FileNotFoundError:
            continue                    # A stage may finish during the scan.
        if (row.get("team", team_key) == team_key and row["pid"] != os.getpid() and set(stage_wos(row)) & set(wos)
                and alive(row["pid"])):
            held.append(row)
    return held
