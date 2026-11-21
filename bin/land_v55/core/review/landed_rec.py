# landed_rec: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landed_rec(team, wo):
    p = team.dir / "wo" / f"{wo}.landed.json"
    return json.loads(p.read_text()) if p.exists() else None
