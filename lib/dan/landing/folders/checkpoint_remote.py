from pathlib import Path

from dan.landing.shared.commands import git
from dan.manifest.checkpoint_remote import checkpoint_remote as named_remote
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


class LocalRemote(Exception):
    """The named remote is a folder on this machine; the message is `<remote>: <url>`."""


def checkpoint_remote(ports: LandingPorts, team: Team) -> str | None:
    """The team's checkpoint remote, or None when the manifest turns it off. LocalRemote is raised for a path or a
    file:// URL."""
    remote = named_remote(team.m)
    if remote is None:
        return None
    url = remote
    if not (Path(remote).is_absolute() or remote.startswith("file://")):
        url = git(ports, team.repo, "config", "--get", f"remote.{remote}.url", check=False).stdout.strip()
        if not url or (":" in url.partition("/")[0] and not url.startswith("file://")):
            return remote
    raise LocalRemote(f"{remote}: {url}")
