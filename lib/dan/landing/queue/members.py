from dan.landing.reach.paths import in_scope
from dan.paths.moves import owe_test_moves
from dan.paths.owners import longest_owners
from dan.ports.landing import LandingPorts


def owe_member_moves(team, entry: dict, rec: dict, moves: list[dict], *, ports: LandingPorts) -> None:
    """owe_test_moves for one work order's moves: each moved file's zones are every zone holding it at the longest
    owned entry (longest_owners), so every tied zone owes its tests (moot fact 23bfaa91), else the work order's own
    zone (D576)."""
    for move in moves:
        for zone in sorted(longest_owners(team.zones, move["path"], in_scope) or {rec["zone"]}):
            owe_test_moves(entry, [move], lambda _path, zone=zone: zone)
