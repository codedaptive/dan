from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import GitError


def tree_fingerprint(ports) -> str | None:
    top = build_worktree(ports)
    if top is None:
        return None
    try:
        head = ports.git.resolve(top)
    except GitError:
        head = ""
    try:
        return f"{head}:{ports.git.snapshot_tree(top)}"
    except Exception:
        return None
