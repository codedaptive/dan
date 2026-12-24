from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.checks.claim_proof_folder import claim_proof_folder
from dan.landing.checks.drop_proof_tree import drop_proof_tree
from dan.landing.checks.sweep_proof_trees import sweep_proof_trees
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

IDENTITY = {
    "GIT_AUTHOR_NAME": "codeteam-land", "GIT_AUTHOR_EMAIL": "codeteam-land@localhost",
    "GIT_COMMITTER_NAME": "codeteam-land", "GIT_COMMITTER_EMAIL": "codeteam-land@localhost",
}


@contextmanager
def compose_pins(ports: LandingPorts, team: Team, commits: list[str]) -> Iterator[Path]:
    """A detached checkout of commits[0] in a temporary proof folder, with each further commit merged into it in order
    (`git merge --no-ff --no-edit`, as IDENTITY), removed after. Raises RuntimeError
    "the pins do not merge cleanly: <paths>" (the conflicted paths, sorted) when a merge does not apply cleanly."""
    repo = str(team.repo)
    ports.git_history.prune_worktrees(repo)
    scratch = Path(ports.files.temporary_folder(prefix="dan-proof-"))
    try:
        claim_proof_folder(ports, scratch)
        sweep_proof_trees(ports, repo)
        tree = scratch / "tree"
        ports.git_history.add_worktree(repo, str(tree), commits[0], detached=True)
        env = {**ports.environment(), **IDENTITY}
        for commit in commits[1:]:
            merge = git(ports, tree, "merge", "--no-ff", "--no-edit", "--no-verify", commit, check=False, env=env)
            if merge.returncode:
                names = git(ports, tree, "diff", "--name-only", "-z", "--diff-filter=U", check=False).stdout
                conflicted = ", ".join(sorted(filter(None, names.split("\0"))))
                raise RuntimeError(f"the pins do not merge cleanly: {conflicted or merge.stderr.strip()}")
        yield tree
    finally:
        drop_proof_tree(ports, repo, scratch, ports.files.discard_folder)
