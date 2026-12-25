from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


@contextmanager
def detached_tree(
    ports: LandingPorts, team: LandingTeam, commit: str, *, prefix: str,
    cleanup_failed: Callable[[Path, Exception], None] | None = None,
) -> Iterator[Path]:
    """A private clone of team.repo, sharing its objects and absent from its worktree list, with commit checked out
    detached in a scratch folder that is discarded on exit. With cleanup_failed, a failed discard is passed to it with
    the scratch folder's path instead of raising."""
    scratch = Path(ports.files.temporary_folder(prefix=prefix))
    tree = scratch / "tree"
    try:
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
