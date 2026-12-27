from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.missing_remote import MissingRemote
from dan.landing.shared.commands import git
from dan.manifest.checkpoint_remote import checkpoint_remote as named_remote
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def checkpoint_remote(ports: LandingPorts, team: Team) -> str | None:
    remote = named_remote(team.m)
    if remote is None:
        return None
    url = git(ports, team.repo, "config", "--get", f"remote.{remote}.url", check=False).stdout.strip()
    if not url and ":" not in remote.partition("/")[0]:
        raise MissingRemote(remote)
    if not url or (":" in url.partition("/")[0] and not url.startswith("file://")):
        return remote
    raise LocalRemote(f"{remote}: {url}")
