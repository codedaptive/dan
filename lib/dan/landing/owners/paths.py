from __future__ import annotations

import fnmatch

from dan.landing.reach.paths import in_scope
from dan.paths.owners import longest_owners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def path_owner(ports: LandingPorts, team: Team, *paths: str) -> str | None:
    """Longest match over all paths, orc for a tie, None for no match."""

    def holds(_path, entry):
        return any(in_scope(candidate, entry) for candidate in paths)

    owners = longest_owners(team.zones, paths[0], holds)
    return "orc" if len(owners) > 1 else next(iter(owners), None)


def specific_owner(ports: LandingPorts, team: Team, path: str) -> str | None:
    """A unique longest match excluding whole-repository entries."""

    def specific(candidate, entry):
        return entry not in (".", "") and in_scope(candidate, entry)

    owners = longest_owners(team.zones, path, specific)
    return next(iter(owners)) if len(owners) == 1 else None


def fix_forward_owner(ports: LandingPorts, team: Team, path: str) -> str:
    """An ambiguous or unowned path falls to orc."""
    return path_owner(ports, team, path) or "orc"


def contract_consumers(team: Team, paths: list[str]) -> set[str]:
    """The team's zones that consume a [land.contracts] pattern one of paths matches, exactly or by fnmatch.

    A contract file (spec v5 §4: a schema, file format, config key or wire protocol) runs every consumer's tests
    whatever else the path reaches; reach and g7_owner_zones both join these zones. A listed consumer that is not
    one of the team's zones is left out."""
    return {
        zone
        for pattern, consumers in (team.cfg.get("contracts") or {}).items()
        if any(path == pattern or fnmatch.fnmatch(path, pattern) for path in paths)
        for zone in consumers
        if zone in team.zones
    }
