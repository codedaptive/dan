from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_trees(team: Team, commits: dict, cfg: Path) -> dict:
    """{name: tree ID} for each name's commit in commits, read with one git rev-parse in the team repository. Git, not
    jj: the team repository is colocated (share/codeteam_jj_setup_repo.py), so a jj commit ID is a git commit ID, and
    jj 0.47.1's templates have no tree ID. Two commits with the same tree hold the same files, which is how G4 tells a
    partner's new commit that changed nothing (its own squash) from one that changed its work."""
    trees = host.codeteam_jj._git(["rev-parse", *(f"{commit}^{{tree}}" for commit in commits.values())], team.repo,
                                  cfg, None).stdout.splitlines()
    return dict(zip(commits, trees))
