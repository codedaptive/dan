# move_tip: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def move_tip(team: Team) -> str | None:
    if team.lab:
        return None
    path = team.dir / "v54-move.json"
    if path.exists():
        return json.loads(path.read_text())["old_integration"]
    return next((row["M"] for row in read_recheck(team) if row.get("move") is True), None)
