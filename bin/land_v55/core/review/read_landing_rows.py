# read_landing_rows: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def read_landing_rows(team: Team) -> list[dict]:
    p = team.dir / "landed.log"
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []
