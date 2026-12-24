from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from dan.ports.landing import LandingPorts

from .version import Version


class ReleaseTag(NamedTuple):
    name: str
    version: Version
    commit: str

    @classmethod
    def from_ref(cls, ports: LandingPorts, repo: Path, ref: str, oid: str) -> ReleaseTag | None:
        if not ref.startswith("refs/tags/v"):
            return None
        name = ref.removeprefix("refs/tags/")
        version = Version.parse(name)
        if version is None or version.major not in (0, 1):
            return None
        commit = ports.git_history.verified_commit(str(repo), oid)
        return cls(name, version, commit) if commit else None
