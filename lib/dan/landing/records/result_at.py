import json

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def result_at(ports: LandingPorts, team: Team, scope: str, name: str, revision: str | None) -> dict | None:
    path = team.root / "results" / f"{scope}.jsonl"
    if revision is None or not ports.files.exists(path):
        return None
    latest = None
    for line in ports.files.lines(path):
        row = json.loads(line)
        if row["name"] == name and row["revision"] == revision:
            latest = row
    return latest
