from __future__ import annotations


def zone_origin(team: Team, zone: str) -> str:
    """The jj revset of zone/<zone>'s origin: the newest commit of the team's base branch (manifest "base", else main)
    in the zone's ancestry."""
    return f"heads(::zone/{zone} & ::{team.m.get('base', 'main')})"
