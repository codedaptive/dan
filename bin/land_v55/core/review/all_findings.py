# all_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def all_findings(team):
    for p in sorted((team.dir / "findings").glob("*.json")):
        try:
            yield from json.loads(p.read_text())
        except ValueError:
            pass
