from pathlib import Path

import dan.landing.checks.base_red_filter as base_red_filter
import dan.landing.checks.proof as proof
import dan.landing.publication.reset as publication_reset
from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.landing.checks.held_failure import held_failure
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def jin_base_run(
    ports: LandingPorts, team: LandingTeam, rec: dict, folder: Path, failures: list[str]
) -> tuple[list[str], bool]:
    rows = base_red_filter.base_rows(ports, team, rec["base"], [f.partition(":")[0] for f in failures])
    passed = [row["test"] for row in rows if row["outcome"] == "pass"]
    if all(held_failure(passed, failure) for failure in failures):
        return failures, False
    publication_reset.reset_landing(ports, team, rec, folder)
    result = proof.prove_at(ports, team, rec["base"], level="rit", base=rec["position"])
    base_lines = g7_failure_lines(result)
    return [f for f in failures if not held_failure(base_lines, f)], True
