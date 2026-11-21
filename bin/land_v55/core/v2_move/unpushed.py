# unpushed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unpushed(team, ex, branch):
    """Files a v2 lane branch changes that are not on exchange: the lane's diff since its last merge with exchange
    (push-up squashed its earlier commits onto exchange and merged exchange back, so those are not counted)."""
    base = out(team.repo, "merge-base", ex, branch)
    return [f for f in out(team.repo, "diff", "--name-only", base, branch).splitlines() if f]
