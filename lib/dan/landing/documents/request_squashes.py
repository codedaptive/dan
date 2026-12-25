from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def request_squashes(ports: LandingPorts, team: Team) -> list[tuple[str, str, str]]:
    """Each request squash at refs/wuji/request-squash/<zone>/rwt-<request> (the name wo-cut registers the request
    under with Wuji) as (its `docs:<request>` key, its zone, its commit), in ref order, read with git in team.repo."""
    refs = ports.history_git(
        ["for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/request-squash/"], team.repo
    ).stdout
    found = []
    for line in refs.splitlines():
        ref, commit = line.split()
        zone, _, request = ref.removeprefix("refs/wuji/request-squash/").rpartition("/")
        found.append((f"docs:{request.removeprefix('rwt-')}", zone, commit))
    return found
