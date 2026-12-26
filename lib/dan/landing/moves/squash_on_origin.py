from __future__ import annotations

from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_on_origin(ports: LandingPorts, team: Team, zone: str, base: str) -> bool:
    """Whether base holds a squash of the zone that its zone/<zone> branch does not: a commit in zone/<zone>..base with
    the line `Wuji-Zone: <zone>` and a `Wuji-Squash-Of:` line, and no `Wuji-Squash-Request:` line (a squash of one
    request, not of the zone). False when git cannot answer."""
    try:
        log = git(ports, team.repo, "log", "--format=%B%x00", f"refs/heads/zone/{zone}..{base}", check=False)
    except (OSError, ProcessError):
        return False
    if log.returncode:
        return False
    messages = ([line.strip() for line in message.splitlines()] for message in log.stdout.split("\0"))
    return any(
        f"Wuji-Zone: {zone}" in lines
        and any(line.startswith("Wuji-Squash-Of:") for line in lines)
        and not any(line.startswith("Wuji-Squash-Request:") for line in lines)
        for lines in messages
    )
