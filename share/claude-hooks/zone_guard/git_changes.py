"""git_changes: the paths a Wuji request folder changed itself, read with git (SPEC v5.5 §18.2 (What crosses) and
§18.3 (G1 checks it)).

What the request changed is its working tree against its base (request_base: the merge-base with `zone/<lane>`,
raised to the record's `base`) for committed and uncommitted tracked changes, plus its untracked files. A merge commit
between the base and HEAD refuses (None); commits copied in by rebase or cherry-pick are not merges and count as the
request's own.
"""
from pathlib import Path

from zone_guard.guard_git import guard_git
from zone_guard.request_base import request_base


def git_changes(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, sorted, or None when a git call exits non-zero,
    no base can be picked, or a merge sits between the base and HEAD. A git that cannot start raises, and the
    caller refuses."""
    base = request_base(root)
    if base is None:
        return None
    merges = guard_git(root, "rev-list", "--merges", f"{base}..HEAD")
    if merges is None or merges.strip():
        return None
    # --no-relative and a cwd at the folder's top keep the paths repo-relative whatever the user's config says.
    diff = guard_git(root, "diff", "--name-only", "-z", "--no-renames", "--no-relative", "--no-ext-diff", base, "--")
    untracked = guard_git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if diff is None or untracked is None:
        return None
    return sorted({path for path in (diff + untracked).split("\0") if path})
