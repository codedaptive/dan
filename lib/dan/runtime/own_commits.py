def own_commits(log: str, wo: str, zone: str) -> tuple[list[str], list[str]]:
    own = []
    untrailered = []
    for line in log.splitlines():
        commit, _, values = line.partition("\0")
        requests, _, worktrees = values.partition("\0")
        if f"rwt-{wo}" in requests.split("\x1f") or f"req/{zone}/rwt-{wo}" in worktrees.split("\x1f"):
            own.append(commit)
        else:
            untrailered.append(commit)
    return own, untrailered
