from __future__ import annotations

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.integration as landing_integration
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.shared.commands import CONFLICT
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_would_merge(ports: LandingPorts, team, a):
    """Try the commit a.change resolves to onto integration in a throwaway merge and report its conflicts; integration
    never moves (SPEC v5.5 §7.3). A change that does not resolve exits 1. The lines printed name a.change as given.
    When that commit is the squash out of a landing set member's zone, the merge also takes each other member zone's
    squash out, in set order, since the members land together (§17 step 5, `ccwuji would-merge <squash> --with
    <partner squash>...`); a member zone with none is named on a line and left out. Exit 0 clean, 2 conflicted."""
    require_landing(ports, "would-merge", team)
    with jj_failures(ports, f"would-merge {a.change}"):
        commit = ports.history.resolve_revision(team.repo, a.change)[1]
        check = ports.history.would_merge(
            team.repo,
            team.integration,
            commit,
            f"would-merge check {a.change}",
            partners=_partner_squashes(ports, team, a.change, commit),
        )
    if check.clean:
        ports.emit(f"would-merge {a.change}: clean")
        return
    ports.emit(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        ports.emit(f"  {path}")
    raise SystemExit(CONFLICT)


def _partner_squashes(ports: LandingPorts, team: Team, change: str, commit: str) -> list[str]:
    """The other member zones' squash out commits, in set order, when commit is the squash out of a zone in a landing
    set (zone_squash_commit); none otherwise. Only zones in a set are asked, so a team with no set reads no squash
    here. change names the squash in the lines printed."""
    for zone in folders_coordinators.v55_zones(team):
        held = folders_membership.landing_set(ports, team, zone)
        if held is None or landing_integration.zone_squash_commit(ports, team, zone) != commit:
            continue
        squashes = []
        for partner in held["zones"]:
            if partner == zone:
                continue
            if (squash := landing_integration.zone_squash_commit(ports, team, partner)) is None:
                ports.emit(f"would-merge {change}: zone {partner} has no squash out; checked without it")
            else:
                squashes.append(squash)
        return squashes
    return []
