from collections.abc import Iterable

from dan.landing.folders.partners_out import partners_out
from dan.landing.landing.carried_children import carried_children
from dan.landing.landing.feature_parents import feature_parents
from dan.landing.landing.producer_links import producer_links
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def returning_partners(
    ports: LandingPorts,
    team: LandingTeam,
    members: list[dict],
    out: Iterable[str],
    carried: dict[str, dict[str, str]] | None = None,
) -> dict[str, list[str]]:
    """partners_out plus each feature consumer of a returning member, transitively: {change_id: the returning members
    it goes back with}, in batch order. carried is carried_children's answer by change ID, read from each member's
    commit when not given."""
    if carried is None:
        commits = {member["change_id"]: member["commit"] for member in members}
        carried = carried_children(ports, team, commits, feature_parents(ports, team))
    producers = producer_links(ports, {member["change_id"]: member["zone"] for member in members}, carried)
    returning, found = set(out), {}
    while True:
        added = partners_out(ports, team, members, returning)
        for cid, linked in producers.items():
            if cid not in returning and (causes := [producer for producer in linked if producer in returning]):
                added.setdefault(cid, causes)
        if not added:
            return {m["change_id"]: found[m["change_id"]] for m in members if m["change_id"] in found}
        found.update(added)
        returning |= added.keys()
