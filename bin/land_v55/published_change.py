from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_change(team: Team, key: str) -> dict | None:
    """The PUBLISHED_FILE row of the change whose ID is key or starts with it; the last row when that change was
    published more than once. None when no published change matches; dies when key starts two different change IDs."""
    rows = [row for row in host.published_rows(team) if row["change_id"].startswith(key)]
    ids = sorted({row["change_id"] for row in rows})
    if len(ids) > 1:
        host.die(f"{key}: ambiguous, it starts the published changes {', '.join(ids)}; give more of the change ID")
    return rows[-1] if rows else None
