# commit_times: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def commit_times(team: Team, commits: list[str]) -> dict[str, int]:
    """Each commit's committer time, in seconds."""
    if not commits:
        return {}
    lines = out(team.repo, "show", "-s", "--format=%H %ct", *commits).split()
    return {lines[i]: int(lines[i + 1]) for i in range(0, len(lines) - 1, 2)}
