from dan.model.request_trailer import request_values


def own_commits(log: str, wo: str, zone: str) -> tuple[list[str], list[str]]:
    rows = []
    for line in log.splitlines():
        commit, _, values = line.partition("\0")
        requests, _, worktrees = values.partition("\0")
        requests, worktrees = request_values(requests), request_values(worktrees)
        if f"rwt-{wo}" in requests or f"req/{zone}/rwt-{wo}" in worktrees:
            rows.append((commit, "own"))
        elif any(requests) or any(worktree.startswith("req/") for worktree in worktrees):
            rows.append((commit, "other"))
        else:
            rows.append((commit, "bare"))
    if not any(kind == "own" for _, kind in rows):
        return [], [commit for commit, _ in rows]
    return [commit for commit, kind in rows if kind != "other"], [commit for commit, kind in rows if kind == "other"]
