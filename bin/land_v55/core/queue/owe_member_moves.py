# owe_member_moves: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def owe_member_moves(team: Team, entry: dict, rec: dict, moves: list[dict]) -> None:
    """owe_test_moves for one work order's moves: each moved file's zone is the zone that owns it, else the work
    order's own zone (D576)."""
    owe_test_moves(entry, moves, lambda path: owning_zone(team.zones, path, in_scope) or rec["zone"])
