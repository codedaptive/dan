# features_due_locked: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def features_due_locked(team: Team, force: str | None = None) -> list:
    with Lock(team):
        return features_due(team, force=force)
