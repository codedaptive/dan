from collections.abc import Iterable

import dan.landing.publication.followups as publication_followups
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def covered_orders(ports: LandingPorts, team: Team, commits: Iterable[str | None]) -> list[str]:
    return sorted({
        order
        for commit in commits if commit
        for order in publication_followups.squash_wos(ports, team.repo, commit) or []
    })
