from dan.paths.patterns import path_matches
from dan.paths.walls import ORCHESTRATOR, Walls


def _orchestrator_words(rule: Walls, rel: str, own: str | None) -> str:
    in_zone = rule.zone != "." and (rel == rule.zone or rel.startswith(rule.zone + "/"))
    if in_zone and (own is None or len(rule.zone) > len(own)):
        entry, side = f"zone folder `{rule.zone}`", "zone folder"
    elif own is not None:
        entry, side = f"owns entry `{own}`", "owns"
    else:
        return ""
    winner = next(p for p in rule.orchestrator_owns
                  if path_matches(rel, p) or path_matches(rel.casefold(), p.casefold()))
    return (f": its entry `{winner}` wins over the {rule.lane} lane's {entry}, "
            f"since orchestrator_owns comes before a lane's {side}")


def overlap_words(rule: Walls, rel: str, owner: str) -> str:
    own = max((p for p in rule.owns if path_matches(rel, p)), key=len, default=None)
    if owner == ORCHESTRATOR:
        return _orchestrator_words(rule, rel, own)
    if own is None or not rule.walled():
        return ""
    lane, winner = max(((n, p) for n, p in rule.others() if path_matches(rel.casefold(), p.casefold())),
                       key=lambda e: (len(e[1]), e[0] == owner), default=(None, None))
    if winner is None or len(winner) < len(own):
        return ""
    return (": " + ("its" if lane == owner else f"the {lane} lane's")
            + f" entry `{winner}` wins over the {rule.lane} lane's owns entry `{own}`")
