from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def approval_record(team: Team, change_id: str) -> dict | None:
    """The change's approval record, approvals/<change_id>.json, or None when it is missing, unreadable or not a JSON
    object."""
    try:
        record = host.json.loads((team.dir / "approvals" / f"{change_id}.json").read_text())
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None
