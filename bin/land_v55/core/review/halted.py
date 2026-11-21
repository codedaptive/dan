# halted: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def halted(team):
    return (team.root / "team" / "HALTED").exists()
