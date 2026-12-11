# read_recheck: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def read_recheck(team: Team) -> list[dict]:
    path = team.dir / "recheck.jsonl"
    rows = []
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            rows.append(json.loads(line))
        except ValueError:
            rows.append({"bad": line, "done": "unreadable"})
    return rows
