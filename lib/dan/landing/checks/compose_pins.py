from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.checks.detached_tree import detached_tree
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

IDENTITY = {
    "GIT_AUTHOR_NAME": "codeteam-land", "GIT_AUTHOR_EMAIL": "codeteam-land@localhost",
    "GIT_COMMITTER_NAME": "codeteam-land", "GIT_COMMITTER_EMAIL": "codeteam-land@localhost",
}


@contextmanager
def compose_pins(ports: LandingPorts, team: Team, commits: list[str]) -> Iterator[Path]:
    """A detached checkout of commits[0] in a temporary private clone, with each further commit merged into it in order
    (`git merge --no-ff --no-edit`, as IDENTITY), removed after. The clone's folder records its owner (owner.json), so
    sweep_proof_trees removes it once that owner is dead. Raises RuntimeError
    "the pins do not merge cleanly: <paths>" (the conflicted paths, sorted) when a merge does not apply cleanly."""
    with detached_tree(ports, team, commits[0], prefix="dan-proof-") as tree:
        env = {**ports.environment(), **IDENTITY}
        for commit in commits[1:]:
            merge = git(ports, tree, "merge", "--no-ff", "--no-edit", "--no-verify", commit, check=False, env=env)
            if merge.returncode:
                names = git(ports, tree, "diff", "--name-only", "-z", "--diff-filter=U", check=False).stdout
                conflicted = ", ".join(sorted(filter(None, names.split("\0"))))
                raise RuntimeError(f"the pins do not merge cleanly: {conflicted or merge.stderr.strip()}")
        yield tree
