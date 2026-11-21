# set_label: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def set_label(members: list[tuple[dict, str | None]]) -> str | bool:
    """A set's label: False when any member builds, since a member built with the others says nothing (D412);
    else test-move's when any member moved tests (D576), comment-only's when any member is, else docs-only's."""
    kinds = [kind for _, kind in members]
    if not all(kinds):
        return False
    if "test-move" in kinds:
        return moves_label([move for rec, _ in members for move in rec.get("moved_tests", [])])
    return no_build_label("comment-only" if "comment-only" in kinds else "docs-only")
