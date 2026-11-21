# integration_holders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def integration_holders(team):
    """Worktrees on landing or integration; only a lab team's base checkout may hold its single branch."""
    paths, cur = [], None
    refs = {f"branch refs/heads/{team.integration}", f"branch refs/heads/{team.landing}"}
    for line in out(team.repo, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            cur = line[9:]
        elif line in refs:
            paths.append(cur)
    return paths
