"""lane_branch_head: the commit a local branch points at, read with git; None when there is no such branch."""
import subprocess
from pathlib import Path


def lane_branch_head(repo: Path | str, branch: str | None) -> str | None:
    """The head of refs/heads/<branch> in repo, or None for no branch name (git is not run) or no such branch."""
    if not branch:
        return None
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", f"refs/heads/{branch}"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None
