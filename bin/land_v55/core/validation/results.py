# results: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def results(team):
    p = team.dir / "results.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
