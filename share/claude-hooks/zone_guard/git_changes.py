"""git_changes: the paths a Mortar request folder changed itself, read with git (SPEC v5.5 §18's same-request input
rule, for a team whose history is "mr").

The request started at its merge-base with the zone branch `zone/<lane>`; what it changed is its working tree against
that base (committed and uncommitted tracked changes) plus its untracked files. Mortar's join rebases the request onto
the zone, so while the zone branch only moves forward its commits stay below the base and do not count. The base is the
live ref, so a zone rewritten onto a new origin under an open folder, or a zone branch moved back, makes zone commits
count. A merge commit between the base and HEAD refuses (None); commits copied in by rebase or cherry-pick are not
merges and count as the request's own.
"""
import os
import subprocess
from pathlib import Path

from zone_guard.config import LANE

_GIT_SECONDS = 10   # a pretool hook holds the agent's tool call while git runs, so git gets a bound


def _git(root: Path, *args: str) -> str | None:
    """git's output in root, or None when it exits non-zero. No GIT_* variable of the hook's environment reaches git,
    so a GIT_DIR or GIT_INDEX_FILE there cannot point it at another repository or index."""
    run = subprocess.run(["git", *args], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                         timeout=_GIT_SECONDS,
                         env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")})
    return run.stdout if run.returncode == 0 else None


def git_changes(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, sorted, or None when a git call exits non-zero or
    a merge sits between the base and HEAD. A git that cannot start or runs past the timeout raises, and the caller
    refuses."""
    merge_base = _git(root, "merge-base", f"refs/heads/zone/{LANE}", "HEAD")
    if merge_base is None:
        return None
    base = merge_base.strip()
    merges = _git(root, "rev-list", "--merges", f"{base}..HEAD")
    if merges is None or merges.strip():
        return None
    # --no-relative and a cwd at the folder's top keep the paths repo-relative whatever the user's config says.
    diff = _git(root, "diff", "--name-only", "-z", "--no-renames", "--no-relative", "--no-ext-diff", base, "--")
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if diff is None or untracked is None:
        return None
    return sorted({path for path in (diff + untracked).split("\0") if path})
