# review_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_files(team: Team, commits: list[str]) -> list[str]:
    return list(dict.fromkeys(file for commit in commits for file in
                             out(team.repo, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit).splitlines()))
