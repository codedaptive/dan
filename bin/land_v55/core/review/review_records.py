# review_records: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_records(team: Team) -> dict[str, dict]:
    return {r["wo"]: r for p in sorted((team.dir / "reviews").glob("*.json"))
            for r in [json.loads(p.read_text())] if r.get("stage") == 3}
