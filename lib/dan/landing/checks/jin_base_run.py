from pathlib import Path

import dan.landing.checks.base_red_filter as base_red_filter
import dan.landing.publication.reset as publication_reset
from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.checks.base_failure_lines import base_failure_lines
from dan.landing.checks.held_failure import held_failure
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def jin_base_run(
    ports: LandingPorts, team: LandingTeam, rec: dict, folder: Path, failures: list[str],
    *, base_lines: list[str] | None = None,
) -> tuple[list[str], bool]:
    rows = base_red_filter.base_rows(ports, team, rec["base"], [bare_test_id(f).partition(":")[0] for f in failures])
    passed = [row["test"] for row in rows if row["outcome"] == "pass"]
    if all(held_failure(passed, failure) for failure in failures):
        return failures, False
    publication_reset.reset_landing(ports, team, rec, folder)
    if base_lines is None:
        base_lines = base_failure_lines(ports, team, rec)
    return [f for f in failures if not held_failure(base_lines, f)], True
