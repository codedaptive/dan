from __future__ import annotations

from dan.landing.comment_only.changes import diff_code_files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def code_read_docs(team: Team, paths: list[str]) -> list[str]:
    """SPEC v5.5 §8 step 5 (ffcf73df): the paths, in their order, that are documents (ending with one of the team's
    docs_only_suffixes, default .md) under a code_read_docs prefix (default ["roles/"]). The code reads documents
    under these prefixes, so a change to one is code (decision c3b0047b)."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    prefixes = tuple(team.c("code_read_docs", ["roles/"]))
    return [path for path in paths if path.endswith(docs) and path.startswith(prefixes)]


def comment_only_squash(ports: LandingPorts, team: Team, commit: str, base: str | None = None) -> bool:
    """SPEC v5.5 §8 step 5: the squash changes something and only comments, by diff_code_files against `base`, or
    without it against its parent (the origin it was made on or moved onto). Documents (the team's docs_only_suffixes,
    default .md) count as comments, except the code-read documents (code_read_docs: under a code_read_docs prefix,
    default ["roles/"]): the code reads those files, so a change to one is code. A file in a language with no rule
    counts as code. An unreadable squash is not comment-only."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    try:
        found = diff_code_files(ports, team.repo, base or f"{commit}^", commit, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if found is None or not found[0] or found[1]:
        return False
    return not code_read_docs(team, found[0])
