from __future__ import annotations

from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def producers_stand(ports: LandingPorts, team: Team, zone: str, ran: str, revisions: dict[str, str]) -> bool:
    """Whether a pass that ran against the revision key ran stands on the producer revisions of now (SPEC v5.5 §17A
    step 5): it ran with the same producers, and none has changed within zone's reach."""
    seen = dict(part.split("=", 1) for part in ran.split(",") if part)
    return seen.keys() == revisions.keys() and not any(
        touches_zone(team.zones,
                     git(ports, team.repo, "diff", "--name-only", seen[name], commit).stdout.splitlines(), zone)
        for name, commit in revisions.items() if seen[name] != commit)
