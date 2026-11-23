# owe_member_moves: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def owe_member_moves(team: Team, entry: dict, rec: dict, moves: list[dict]) -> None:
    """owe_test_moves for one work order's moves: each moved file's zones are every zone holding it at the longest
    owned entry (longest_owners), so every tied zone owes its tests (moot fact 23bfaa91), else the work order's own
    zone (D576)."""
    for move in moves:
        for zone in sorted(longest_owners(team.zones, move["path"], in_scope) or {rec["zone"]}):
            owe_test_moves(entry, [move], lambda _path, zone=zone: zone)
