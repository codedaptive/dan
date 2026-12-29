from __future__ import annotations

import json
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def producer_side(ports: LandingPorts, team: Team, child: dict) -> str | None:
    """The commit a consumer takes from the producer child (SPEC v5.5 §17A step 2): its recorded squash, else its
    recorded joined zone commit, each exactly as recorded even when the zone has moved since, else its open folder's
    last commit. None when there is nothing to take."""
    if commit := child.get("squash") or child.get("joined"):
        return commit
    record = team.wo_file(child["id"])
    if ports.files.exists(record):
        tree = json.loads(ports.files.read_text(record)).get("tree")
        if tree and ports.files.is_dir(Path(tree)):
            return ports.git_history.resolve(tree)
    return None
