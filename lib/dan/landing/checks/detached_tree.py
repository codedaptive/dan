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
    """A detached worktree of team.repo at commit in a scratch folder, removed with the folder on exit. With
    cleanup_failed, a cleanup step that fails is passed to it with its path instead of raising, and a failed removal
    is followed by a prune of the repo's worktrees."""
    repo = str(team.repo)
    scratch = Path(ports.files.temporary_folder(prefix=prefix))
    tree = scratch / "tree"
    removed = True
    try:
        ports.files.ensure_folder(tree)
        ports.git_history.prune_worktrees(repo)
        ports.git_history.add_worktree(repo, str(tree), commit, detached=True)
        try:
            yield tree
        finally:
            removed = _step(lambda: ports.git_history.remove_worktree(repo, str(tree), force=1), tree, cleanup_failed)
    finally:
        _step(lambda: ports.files.discard_folder(scratch), scratch, cleanup_failed)
        if not removed:
            _step(lambda: ports.git_history.prune_worktrees(repo), tree, cleanup_failed)


def _step(action: Callable[[], None], path: Path, cleanup_failed: Callable[[Path, Exception], None] | None) -> bool:
    if cleanup_failed is None:
        action()
        return True
    try:
        action()
    except Exception as error:
        cleanup_failed(path, error)
        return False
    return True
