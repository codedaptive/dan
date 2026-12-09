"""member_descriptions: the descriptions of the commits a squash replaces, read from the history the team keeps."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def member_descriptions(team: Team, origin: str, key: str, cfg: Path) -> str:
    """The descriptions of the commits origin..key, each followed by a newline, from git log in the team repository
    (the zone's branch is a git branch there)."""
    return host.codeteam_jj._git(["log", "--format=%B", f"{origin}..{key}"], team.repo, cfg, None).stdout
