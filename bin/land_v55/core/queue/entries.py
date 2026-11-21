# entries: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def entries(team):
    return sorted(p for p in (team.dir / "queue").iterdir() if p.suffix == ".json")
