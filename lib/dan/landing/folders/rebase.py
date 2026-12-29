from __future__ import annotations


from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import git
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def pass_stands(ports: LandingPorts, team: Team, rec: dict, before: dict | None, result) -> bool:
    """Whether the request's G1 pass stands after ccwuji join answered moved (SPEC v5.5 §17 step 3, "A pass stands"):
    `before` is `ccwuji status` read in the request folder before the join (None when it was not read), whose partner
    tips are what G1 ran on. It stands when the join moved with no conflicts, the zone itself had not moved, at least
    one partner's tip moved (partners matched by zone and request against `ccwuji status` read again, on the new
    merge), and no moved partner's commits change a file in the member zone's scope directories (team.zones, by
    touches_zone). A ccwuji refusal on the second read means it does not stand. A feature child's partners are its
    producers, so its pass stands (§17A step 5) when nothing in its zone's scope directories changed between the merge
    it ran on and the new one, whether a producer or its own zone moved."""
    if before is None or result.status != "moved" or result.conflicts:
        return False
    if before.get("zone_moved") and "parent" not in rec:
        return False
    try:
        after = ports.history.wuji.status(rec["tree"])
    except JjError:
        return False
    if "parent" in rec:
        changed = git(ports, rec["tree"], "diff", "--name-only", before["base"], after["base"]).stdout.splitlines()
        return not touches_zone(team.zones, changed, rec["zone"])
    return _moved_partners_stand(ports, team, rec, before, after)


def _moved_partners_stand(ports: LandingPorts, team: Team, rec: dict, before: dict, after: dict) -> bool:
    ran_on = {(p["zone"], p.get("request")): p["tip"] for p in before.get("partners", ())}
    moves = [(ran_on[key], p["tip"]) for p in after.get("partners", ())
             if ran_on.get(key := (p["zone"], p.get("request")), p["tip"]) != p["tip"]]
    return bool(moves) and not any(
        touches_zone(team.zones, git(ports, rec["tree"], "diff", "--name-only", old, new).stdout.splitlines(),
                          rec["zone"])
        for old, new in moves)
