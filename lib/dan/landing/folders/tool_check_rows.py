from __future__ import annotations

import json
from errno import ENOENT

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def tool_check_rows(ports: LandingPorts, team: Team, wo: str) -> list[dict]:
    """The JSON object lines of the work order's tool-check record, in file order; none when it is missing."""
    try:
        lines = ports.files.read_text(team.dir / "checks" / f"{wo}.jsonl").splitlines()
    except OSError as exc:
        if exc.errno != ENOENT:
            raise
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows
