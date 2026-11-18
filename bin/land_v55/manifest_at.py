from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def manifest_at(team: Team, ref: str) -> dict:
    """The team manifest as it was at ref, read from the repository by its path relative to team.repo. Outside the
    repository the disk copy is the only source, so team.m is returned. In the repository but not at ref, that ref has
    no manifest, so {} is returned: no [layers] order, so no violations at that ref. Only a missing manifest reads as
    no order: a bad ref still fails in layer_violations' ls-tree. A manifest at ref that is not valid TOML stops the
    command."""
    try:
        rel = team.manifest.relative_to(team.repo).as_posix()
    except ValueError:
        return team.m
    shown = host.git(team.repo, "show", f"{ref}:{rel}", check=False)
    if shown.returncode != 0:
        return {}
    try:
        return host.tomllib.loads(shown.stdout)
    except host.tomllib.TOMLDecodeError as error:
        host.die(f"{ref}:{rel}: not valid TOML: {error}")
