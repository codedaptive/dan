from __future__ import annotations


def release_team(team: Team) -> bool:
    """Whether the team is switched to the publisher's step (SPEC v5.5 §12, "The publisher's step is code"): its
    [land] release is the TOML boolean true. Then main moves only by `release`, and the live checkout follows main
    there, not the base at G8. A string or a number leaves it off, as [land] v55 does."""
    return (team.m.get("land") or {}).get("release") is True
