# own_checkout: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def own_checkout(team: Team) -> bool:
    return team.repo.resolve() == HERE.parent.resolve()
