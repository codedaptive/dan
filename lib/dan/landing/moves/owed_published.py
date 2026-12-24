from __future__ import annotations

from collections.abc import Iterable

from dan.landing.moves.squash_on_origin import squash_on_origin
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def owed_published(ports: LandingPorts, team: Team, previous: dict, movers: Iterable[str], base: str) -> list[str]:
    """The zones owed an after-publish call of their own, named as the published zone: each zone the previous record
    marks published, then each mover with a PUBLISHED_FILE row, in that order, whose zone/<zone> branch does not hold
    its newest row's landed commit (its commit when it has none), then each other mover with a squash on base that its
    branch does not hold (squash_on_origin), row or not. A marked zone with no row stays owed."""
    from dan.landing.moves.records import unmoved_published

    newest = {row.get("zone"): row.get("landed") or row.get("commit") for row in published_rows(ports, team)}
    owed = []
    for zone in dict.fromkeys([*unmoved_published(previous), *(z for z in movers if newest.get(z))]):
        landed = newest.get(zone)
        try:
            held = bool(landed) and not git(
                ports, team.repo, "merge-base", "--is-ancestor", landed, f"refs/heads/zone/{zone}", check=False
            ).returncode
        except OSError:
            held = False
        if not held:
            owed.append(zone)
    return [*owed, *(z for z in movers if z not in owed and squash_on_origin(ports, team, z, base))]
