from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.checks.claim_proof_folder import claim_proof_folder
from dan.landing.checks.proof_folder_parent import proof_folder_parent
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


@contextmanager
def detached_tree(
    ports: LandingPorts, team: LandingTeam, commit: str, *, prefix: str,
    cleanup_failed: Callable[[Path, Exception], None] | None = None,
) -> Iterator[Path]:
    """A private clone of team.repo, sharing its objects and absent from its worktree list, with commit checked out
    detached in a scratch folder that records its owner and is discarded on exit. With cleanup_failed, a failed discard
    is passed to it with the scratch folder's path instead of raising."""
    parent = proof_folder_parent(ports)
    ports.files.ensure_folder(parent)
    scratch = Path(ports.files.temporary_folder(parent=parent, prefix=prefix))
    tree = scratch / "tree"
    try:
        claim_proof_folder(ports, scratch)
        ports.files.ensure_folder(tree)
        ports.git_history.clone_for_checks(str(team.repo), str(tree))
        ports.git_history.checkout(str(tree), commit, detached=True, force=True)
        yield tree
    finally:
        try:
            ports.files.discard_folder(scratch)
        except Exception as error:
            if cleanup_failed is None:
                raise
            cleanup_failed(scratch, error)
