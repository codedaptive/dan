"""squash_holds: the v5.5 squashes held out of a batch, by change ID."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def squash_holds(team: Team) -> dict:
    """HOLDS_FILE's records, {change_id: {"zone", "by", "at", "because"}}; {} when the file is absent."""
    path = team.dir / host.HOLDS_FILE
    return host.json.loads(path.read_text()) if path.exists() else {}
