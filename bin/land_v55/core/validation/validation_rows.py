# validation_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validation_rows(team: Team) -> list[dict]:
    path = team.dir / "validation-results.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
