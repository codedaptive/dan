from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def manifest_at(team: Team, ref: str) -> dict:
    """The team manifest as it was at ref, read from the repository by its path relative to team.repo. When the
    manifest is not in the repository, or not at that ref, the disk copy (team.m) is the only one there is, so it is
    returned. A manifest at ref that is not valid TOML stops the command."""
    try:
        rel = team.manifest.relative_to(team.repo).as_posix()
    except ValueError:
        return team.m
    shown = host.git(team.repo, "show", f"{ref}:{rel}", check=False)
    if shown.returncode != 0:
        return team.m
    try:
        return host.tomllib.loads(shown.stdout)
    except host.tomllib.TOMLDecodeError as error:
        host.die(f"{ref}:{rel}: not valid TOML: {error}")
