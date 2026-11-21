# no_build_kind: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def no_build_kind(team: Team, rec: dict, files: list[str]) -> str | None:
    """'docs-only' (documents only, or no file: a Doc-Level declaration), 'comment-only', 'test-move' (moves_kind,
    D576), or None: a normal landing."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    if not files or docs_only(files, docs):
        return "docs-only"
    try:
        base = own_base(team, rec["tree"])
        return "comment-only" if comment_only(rec["tree"], base, docs) else moves_kind(team, rec, base, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return None                                   # unreadable: a normal landing
