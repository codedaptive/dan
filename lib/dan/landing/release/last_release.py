from pathlib import Path

from dan.ports.landing import LandingPorts

from .release_tag import ReleaseTag


def last_release(ports: LandingPorts, repo: Path, main: str) -> ReleaseTag | None:
    refs = ports.git_history.refs(str(repo), ("refs/tags/",), merged=main)
    tags = (ReleaseTag.from_ref(ports, repo, ref, oid) for ref, oid in refs.items())
    return max((tag for tag in tags if tag), key=lambda tag: tag.version, default=None)
