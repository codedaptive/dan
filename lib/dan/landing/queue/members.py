from dan.landing.api_delta.declarations import api_delta
from dan.landing.interface_changes.callers import interface_changes
from dan.landing.reach.paths import in_scope
from dan.landing.review.orders import tag_wo
from dan.paths.moves import owe_test_moves
from dan.paths.owners import longest_owners
from dan.ports.landing import LandingPorts


def queue_notices(team, rec: dict, a, *, ports: LandingPorts) -> None:
    rec["interface"] = interface_changes(ports, team, rec)
    try:
        rec["api"] = api_delta(ports, team, rec)
    except Exception as e:
        rec["api"] = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
    told = set(rec.get("interface_told", []))
    for sym, zones in rec["interface"].items():
        for z in zones:
            if f"{sym}|{z}" in told:
                continue
            told.add(f"{sym}|{z}")
            team.notify(f"Coord-{z}", "NOTE", f"Interface change coming from zone {rec['zone']} ({rec['wo']}): {sym}. "
                                              "Do not add callers to the old form; your work continues.")
    rec["interface_told"] = sorted(told)
    tag_wo(team, rec, getattr(a, "feature", None), getattr(a, "fixes", None), replace=True, ports=ports)
    if getattr(a, "doc_level", None):
        rec.setdefault("doc_level", []).append({"level": a.doc_level, "doc": getattr(a, "doc", None)})


def owe_member_moves(team, entry: dict, rec: dict, moves: list[dict], *, ports: LandingPorts) -> None:
    """owe_test_moves for one work order's moves: each moved file's zones are every zone holding it at the longest
    owned entry (longest_owners), so every tied zone owes its tests (moot fact 23bfaa91), else the work order's own
    zone (D576)."""
    for move in moves:
        for zone in sorted(longest_owners(team.zones, move["path"], in_scope) or {rec["zone"]}):
            owe_test_moves(entry, [move], lambda _path, zone=zone: zone)
