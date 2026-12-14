"""lane_branch_head: the commit a local branch points at, read with git; None when there is no such branch."""
from pathlib import Path


def lane_branch_head(repo: Path | str, branch: str | None, *, proc) -> str | None:
    """The head of refs/heads/<branch> in repo, or None for no branch name (git is not run) or no such branch."""
    if not branch:
        return None
    r = proc.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", f"refs/heads/{branch}"], stdin=None)
    return r.text().strip() if r.returncode == 0 else None
