from __future__ import annotations

host: object


def landing_when(team: Team, zone: str, commit: str) -> str:
    """When the approved squash at commit lands, for the builder's READY (SPEC v5.5 §8, "A squash that crosses no zone
    lands at once"): at once when it crosses no zone (crosses_zones), else possibly with a squash about to be
    approved."""
    if host.crosses_zones(team, zone, commit):
        return "it crosses zones: it may wait for a squash about to be approved"
    return "it crosses no zone: land it now"
