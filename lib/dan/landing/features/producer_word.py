from __future__ import annotations

from dan.landing.features.producer_side import producer_side
from dan.landing.features.same_work import same_work
from dan.landing.folders.sets import partner_side
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def producer_word(ports: LandingPorts, team: Team, child: dict) -> str | None:
    """The ZONE@COMMIT word by which `ccwuji folder request` merges exactly the work of the producer child's side
    (producer_side). ccwuji takes only a commit of the zone or its request branch, so a squash side is given as the
    zone commit it was made from (Wuji-Squash-Of). None when neither is such a commit holding that work."""
    side = producer_side(ports, team, child)
    if side is None:
        return None
    history, repo, group = ports.git_history, str(team.repo), child["group"]
    refs = {f"refs/heads/zone/{group}", partner_side(ports, team, f"{group}/{child['id']}")}
    for commit in (side, *history.trailer(repo, side, "Wuji-Squash-Of").split()):
        if any(history.is_ancestor(repo, commit, ref) for ref in refs) and same_work(ports, team, commit, side):
            return f"{group}@{commit}"
    return None
