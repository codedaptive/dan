from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def comment_only_squash(team: Team, commit: str) -> bool:
    """SPEC v5.5 §8 step 5: the squash changes something and only comments, by diff_code_files against its parent
    (the origin it was made on or moved onto). Documents (the team's docs_only_suffixes, default .md) count as
    comments, except under a code_read_docs prefix (default ["roles/"]): the code reads those files, so a change to one
    is code. A file in a language with no rule counts as code. An unreadable squash is not comment-only."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    try:
        found = host.diff_code_files(team.repo, f"{commit}^", commit, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if found is None or not found[0] or found[1]:
        return False
    code_read = tuple(team.c("code_read_docs", ["roles/"]))
    return not any(path.endswith(docs) and path.startswith(code_read) for path in found[0])
