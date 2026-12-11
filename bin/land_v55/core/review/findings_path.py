# findings_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# findings: land/findings/<feature>.json (<change> under v5.5, <wo> for tool findings), a list of entries

def findings_path(team, f):
    return team.dir / "findings" / f"{safe(f)}.json"
