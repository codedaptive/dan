from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_rows(team: Team) -> list[dict]:
    """PUBLISHED_FILE's rows in publish order: {time, commit, change_id, zone}."""
    path = team.dir / host.PUBLISHED_FILE
    return [host.json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []
