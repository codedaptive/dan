import dan.landing.checks.proof as proof
from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def base_failure_lines(ports: LandingPorts, team: LandingTeam, rec: dict) -> list[str]:
    return g7_failure_lines(proof.prove_at(ports, team, rec["base"], level="rit", base=rec["position"]))
