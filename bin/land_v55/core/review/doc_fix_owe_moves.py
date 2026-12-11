# doc_fix_owe_moves: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def doc_fix_owe_moves(team: Team, rec: dict, entry: dict, moves: list[dict]) -> None:
    """doc-fix's test moves on its queue entry (owe_member_moves) and on rec["moved_tests"] (D576). A record that
    skipped its build carries the test-move label instead of its docs-only or comment-only one, so its landing still
    counts as a building landing for rechecks (intervening_landings); a building record gets no label."""
    if moves:
        owe_member_moves(team, entry, rec, moves)
        rec["moved_tests"] = rec.get("moved_tests", []) + moves
        if rec.get("no_build"):
            rec["no_build"] = moves_label(rec["moved_tests"])
