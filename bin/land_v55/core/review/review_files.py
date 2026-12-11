# review_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_files(team: Team, commits: list[str]) -> list[str]:
    """The files the commits change; for a merge commit (-c), only those that differ from every parent, so what
    it takes unchanged from one parent is left out."""
    return list(dict.fromkeys(file for commit in commits for file in
                             out(team.repo, "diff-tree", "-c", "--root", "--no-commit-id", "--name-only", "-r",
                                 commit).splitlines()))
