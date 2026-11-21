# stage3_reviewers: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage3_reviewers(team: Team) -> list[str]:
    """The guard alone. Perkins reviews landed work when his orchestrator asks, not in Stage 3 or the feature rounds
    (rule 12, D561)."""
    return [team.c("kong", team.m.get("guard", "Kong"))]
