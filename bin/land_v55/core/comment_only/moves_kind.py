# moves_kind: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def moves_kind(team: Team, rec: dict, base: str, docs: tuple[str, ...]) -> str | None:
    """'test-move' when the tree's own delta from base is documents, comment-only changes and at least one test moved
    into integration or validation, with nothing else D412 reads as code (D576); its moves go on
    rec["moved_tests"]. None otherwise, or when git's diff fails."""
    delta = diff_code_files(rec["tree"], base, "HEAD", docs)
    # No code: nothing for a move to set aside. Code with none left was set aside by at least one move.
    found = delta and delta[1] and diff_test_moves(rec["tree"], base, "HEAD", delta[1], team.c("test_globs", []))
    if not found or found[1]:
        return None
    rec["moved_tests"] = found[0]
    return "test-move"
