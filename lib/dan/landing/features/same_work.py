from __future__ import annotations

from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def same_work(ports: LandingPorts, team: Team, commit: str, side: str) -> bool:
    """Whether commit holds exactly side's work: no path that either changes beyond the base branch differs between
    them, so merging commit brings what side would and no other unpublished work."""
    base = f"refs/heads/{team.m.get('base', 'main')}"

    def changed(*span: str) -> set[str]:
        return set(out(ports, team.repo, "diff", "--name-only", "--no-renames", *span).splitlines())

    return not (changed(f"{base}...{commit}") | changed(f"{base}...{side}")) & changed(side, commit)
