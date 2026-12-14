"""git_changes: the paths a Wuji request folder changed itself, read with git (SPEC v5.5 §18.2 (What crosses) and
§18.3 (G1 checks it)).

What the request changed is its working tree against its base (request_base: the merge-base with `zone/<lane>`,
raised to the record's `base`) for committed and uncommitted tracked changes, plus its untracked files. A merge commit
between the base and HEAD refuses (None); commits copied in by rebase or cherry-pick are not merges and count as the
request's own.
"""
from pathlib import Path

from dan.hooks.zone_guard.request_base import request_base


def git_changes(ctx, root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, sorted, or None when a git call exits non-zero,
    no base can be picked, or a merge sits between the base and HEAD. A git that cannot start raises, and the
    caller refuses."""
    base = request_base(ctx, root)
    if base is None:
        return None
    from dan.model.errors import GitError
    git = ctx.ports.guarded
    try:
        if git.log(str(root), exclude=(base,), merges=True, limit=1):
            return None
        return sorted(set(git.changed_paths(str(root), base)) | set(git.files(str(root), untracked=True)))
    except GitError:
        return None
