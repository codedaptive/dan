from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from dan.landing.folders.ting_index import forget_folder
from dan.ports.landing import LandingPorts


def drop_proof_tree(
    ports: LandingPorts, repo: str, scratch: Path, remove_folder: Callable[[Path], None],
) -> None:
    tree = scratch / "tree"
    warnings = []
    try:
        forget_folder(ports, tree)
    except Exception as error:
        warnings.append(f"Proof index cleanup failed: {error}")
    try:
        ports.git_history.remove_worktree(repo, str(tree), force=1)
        removed = True
    except Exception as error:
        removed = False
        warnings.append(f"Proof worktree cleanup failed: {error}")
    try:
        remove_folder(scratch)
    except Exception as error:
        warnings.append(f"Proof folder cleanup failed: {error}")
    if not removed:
        try:
            ports.git_history.prune_worktrees(repo)
        except Exception as error:
            warnings.append(f"prune failed: {error}")
    if warnings:
        with suppress(Exception):
            ports.emit(" ".join("; ".join(warnings).splitlines()), file=ports.stderr())
