from __future__ import annotations

host: object


def squash_member_subjects(team: Team, origin: str, key: str) -> list[str]:
    """The subjects of the commits origin..key, from git log in the team repository."""
    return host.codeteam_jj._git(["log", "--format=%s", f"{origin}..{key}"], team.repo).stdout.splitlines()
