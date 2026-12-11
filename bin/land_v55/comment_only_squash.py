from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def comment_only_squash(team: Team, commit: str, base: str | None = None) -> bool:
    """SPEC v5.5 §8 step 5: the squash changes something and only comments, by diff_code_files against `base`, or
    without it against its parent (the origin it was made on or moved onto). Documents (the team's docs_only_suffixes,
    default .md) count as comments, except the code-read documents (code_read_docs: under a code_read_docs prefix,
    default ["roles/"]): the code reads those files, so a change to one is code. A file in a language with no rule
    counts as code. An unreadable squash is not comment-only."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    try:
        found = host.diff_code_files(team.repo, base or f"{commit}^", commit, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if found is None or not found[0] or found[1]:
        return False
    return not host.code_read_docs(team, found[0])
