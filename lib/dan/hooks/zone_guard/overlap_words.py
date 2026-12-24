from dan.paths.patterns import path_matches
from dan.paths.walls import ORCHESTRATOR, Walls


def overlap_words(rule: Walls, rel: str, owner: str) -> str:
    own = max((p for p in rule.owns if path_matches(rel, p)), key=len, default=None)
    if own is None:
        return ""
    if owner == ORCHESTRATOR:
        winner = next(p for p in rule.orchestrator_owns
                      if path_matches(rel, p) or path_matches(rel.casefold(), p.casefold()))
        return (f": its entry `{winner}` wins over the {rule.lane} lane's owns entry `{own}`, "
                "since orchestrator_owns comes before a lane's owns")
    if not rule.walled():
        return ""
    lane, winner = max(((n, p) for n, p in rule.others() if path_matches(rel.casefold(), p.casefold())),
                       key=lambda e: (len(e[1]), e[0] == owner), default=(None, None))
    if winner is None or len(winner) < len(own):
        return ""
    whose = "its" if lane == owner else f"the {lane} lane's"
    return f": {whose} entry `{winner}` wins over the {rule.lane} lane's owns entry `{own}`"
