from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_trees(team: Team, commits: dict, cfg: Path) -> dict:
    """{name: tree value} for each name's commit in commits, read with git in the team repository. Git, not jj: the
    team repository is colocated (share/codeteam_jj_setup_repo.py), so a jj commit ID is a git commit ID, and jj
    0.47.1's templates have no tree ID. The value is the tree ID, from one git rev-parse, so two commits with the same
    value hold the same files. For a team that runs ccjin (runs_ccjin) it is the sha256 of the NUL-joined
    `git ls-tree -r -z` listing without the validation/jin/ entries, so the same value means the same files outside
    validation/jin/, and a partner's G4 receipts-only commit leaves it unchanged (SPEC-tatertot-stage5 §2:
    receipts are outside every cover). This is how G4 tells a partner's new commit that changed nothing (its own
    squash, or its receipts) from one that changed its work."""
    if host.runs_ccjin(team):
        return {name: _tree_without_receipts(team, commit, cfg) for name, commit in commits.items()}
    trees = host.codeteam_jj._git(["rev-parse", *(f"{commit}^{{tree}}" for commit in commits.values())], team.repo,
                                  cfg, None).stdout.splitlines()
    return dict(zip(commits, trees))


def _tree_without_receipts(team: Team, commit: str, cfg: Path) -> str:
    # -z: paths unquoted, one entry per NUL, so a path is compared as git stores it.
    listing = host.codeteam_jj._git(["ls-tree", "-r", "-z", commit], team.repo, cfg, None).stdout.split("\0")
    kept = "\0".join(entry for entry in listing if not entry.partition("\t")[2].startswith("validation/jin/"))
    return host.hashlib.sha256(kept.encode()).hexdigest()
