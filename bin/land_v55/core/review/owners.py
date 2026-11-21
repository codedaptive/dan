# owners: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def owners(team):
    """Feature test writers present on the team; the guard reviews before landing. Perkins is not an owner: he reviews
    landed work when his orchestrator asks (D561)."""
    names = {x.get("name") for x in team.m.get("assistants", [])}
    want = ra(team)["owners"] or ["Nagatha"]
    guard = team.c("kong", team.m.get("guard", "Kong"))
    return [o for o in want if o not in (guard, "Perkins") and o in names]
