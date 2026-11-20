from __future__ import annotations


def code_read_docs(team: Team, paths: list[str]) -> list[str]:
    """SPEC v5.5 §8 step 5 (ffcf73df): the paths, in their order, that are documents (ending with one of the team's
    docs_only_suffixes, default .md) under a code_read_docs prefix (default ["roles/"]). The code reads documents
    under these prefixes, so a change to one is code (decision c3b0047b)."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    prefixes = tuple(team.c("code_read_docs", ["roles/"]))
    return [path for path in paths if path.endswith(docs) and path.startswith(prefixes)]
