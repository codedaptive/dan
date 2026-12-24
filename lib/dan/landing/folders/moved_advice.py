from __future__ import annotations

from dan.landing.folders.set_source import set_source
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def moved_advice(ports: LandingPorts, team: Team, rec: dict, advice: str) -> str:
    if record_set := set_source(ports, team, rec):
        return (f"tool-check not carried: its pin moved; run tool-check --set {record_set['name']} and the "
                "request's tests again, then join again")
    return advice
