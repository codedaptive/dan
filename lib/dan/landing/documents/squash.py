"""squash_source: the source commit of a squash commit."""

from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_source(parents: list[str], message: list[str]) -> str:
    """The squash's source from its parents and message lines: its `Wuji-Squash-Of:` trailer, else (a merge) its
    second parent; ValueError when it has neither."""
    source = next(
        (line.removeprefix("Wuji-Squash-Of:").strip() for line in message if line.startswith("Wuji-Squash-Of:")), None
    ) or (parents[1] if len(parents) > 1 else None)
    if source is None:
        raise ValueError("it has no Wuji-Squash-Of trailer and is not a merge")
    return source


def request_squash_ref(ports: LandingPorts, team: Team, key: str) -> tuple[str, str, str] | None:
    """For a `docs:<request>` key, the request squash at refs/wuji/request-squash/<zone>/<request> as (its zone, its
    commit, its change ID: the commit's Wuji-Change-Id trailer), read with git in team.repo; None for any other key or
    when there is no such ref."""
    if not key.startswith("docs:"):
        return None
    git = ports.history_git
    refs = git(["for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/request-squash/"], team.repo).stdout
    for line in refs.splitlines():
        ref, commit = line.split()
        zone, _, request = ref.removeprefix("refs/wuji/request-squash/").rpartition("/")
        if f"docs:{request}" == key:
            trailer = git(["log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", commit], team.repo)
            return zone, commit, trailer.stdout.strip()
    return None
