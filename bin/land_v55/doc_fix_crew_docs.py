from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Spec and rule documents take the request crew (SPEC v5.5:119, Orc #6555), so doc-fix, a fix with no crew, refuses
# them. Fixed folders, not a [land] setting: code_read_docs stays the setting G7 and comment_only_squash
# read, and does not widen or narrow these.
_CREW_DOCS = ("docs/design/", "rules/")


def doc_fix_crew_docs(team: Team, paths: list[str]) -> list[str]:
    """The paths, in their order and once each, that doc-fix refuses as documents: the code-read documents
    (code_read_docs) and the documents (the team's docs_only_suffixes, default .md) under _CREW_DOCS."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code_read = set(host.code_read_docs(team, paths))
    crew = [path for path in paths if path in code_read or (path.endswith(docs) and path.startswith(_CREW_DOCS))]
    return list(dict.fromkeys(crew))
