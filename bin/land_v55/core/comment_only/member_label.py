# member_label: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def member_label(rec: dict, kind: str) -> str:
    """The no-build label on one member's record in a set that skipped its build."""
    if kind == "test-move":
        return moves_label(rec["moved_tests"])
    return no_build_label(kind if kind == "comment-only" else "docs-only")
