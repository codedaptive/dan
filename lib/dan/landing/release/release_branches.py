from dan.landing.validation.target import PromotionRefused
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .branches import Branches


def release_branches(ports: LandingPorts, team: LandingTeam) -> Branches:
    config = team.m.get("branches", {})
    for key in ("candidate", "main"):
        if not config.get(key):
            raise PromotionRefused(f"The manifest lacks [branches] {key}.")
    branches = Branches(team.m.get("base", "main"), config["candidate"], config["main"])
    heads = ports.git_history.refs(str(team.repo), ("refs/heads/",))
    for name in branches:
        if f"refs/heads/{name}" not in heads:
            raise PromotionRefused(f"The branch {name} is missing.")
    return branches
