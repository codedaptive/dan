from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def approved_commit(team: Team, change_id: str) -> str | None:
    """The commit ID the change's approval names, or None when it has none."""
    path = team.dir / "approvals" / f"{change_id}.json"
    return host.json.loads(path.read_text())["commit_id"] if path.is_file() else None
