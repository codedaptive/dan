"""True when a revision names HEAD's commit and the worktree has no changes."""
from dan.model.errors import GitError


def is_clean_head(root, revision, *, ports):
    try:
        commit = ports.git.resolve(str(root), f"{revision}^{{commit}}")
        head = ports.git.resolve(str(root))
    except GitError:
        return False
    return commit == head and not ports.git.status(str(root), untracked="normal")
