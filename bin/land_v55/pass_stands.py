from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def pass_stands(team: Team, rec: dict, before: dict | None, result) -> bool:
    """Whether the request's G1 pass stands after ccwuji join answered moved (SPEC v5.5 §17 step 3, "A pass stands"):
    `before` is `ccwuji status` read in the request folder before the join (None when it was not read), whose partner
    tips are what G1 ran on. It stands when the join moved with no conflicts, the zone itself had not moved, at least
    one partner's tip moved (partners matched by zone and request against `ccwuji status` read again, on the new
    merge), and no moved partner's commits change a file in the member zone's scope directories (team.zones, by
    touches_zone). A ccwuji refusal on the second read means it does not stand."""
    if before is None or before.get("zone_moved") or result.status != "moved" or result.conflicts:
        return False
    try:
        after = host.codeteam_jj.codeteam_ccwuji(["status"], rec["tree"], actor=None)
    except host.codeteam_jj.JjError:
        return False
    ran_on = {(p["zone"], p.get("request")): p["tip"] for p in before.get("partners", ())}
    moves = [(ran_on[key], p["tip"]) for p in after.get("partners", ())
             if ran_on.get(key := (p["zone"], p.get("request")), p["tip"]) != p["tip"]]
    return bool(moves) and not any(
        host.touches_zone(team.zones, host.git(rec["tree"], "diff", "--name-only", old, new).stdout.splitlines(),
                          rec["zone"])
        for old, new in moves)
