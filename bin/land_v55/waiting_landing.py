from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def waiting_landing(team: Team) -> str | None:
    """The change ID of the landing that waits for its verdict in LANDING_FILE, None when no landing waits."""
    path = team.dir / host.LANDING_FILE
    if not path.is_file():
        return None
    return host.json.loads(path.read_text())["change_id"]
