import dan.landing.checks.proof as proof
from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.landing.checks.proof_cause import proof_cause
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def base_failure_lines(ports: LandingPorts, team: LandingTeam, rec: dict) -> list[str]:
    answer = proof.prove_at(ports, team, rec["base"], level="rit", base=rec["position"])
    if answer["exit"] == 3:
        message = f"Jin cannot run, for creator: G7 base comparison at {rec['base']}: {proof_cause(answer)}"
        team.notify("creator", "NOTE", message)
        die(ports, message, 1)
    return g7_failure_lines(answer)
