from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def backed_off(team: Team, before: object, change_id: str | None) -> bool:
    """Whether `before`, a zone's previous moves-record value, is a move ccwuji refused (PUBLISHED_MARK aside) recorded
    under the refused_key the zone has now, its squash out being change_id (None when it has none); the key is
    computed only for a refused value."""
    value = before.removeprefix(host.PUBLISHED_MARK) if isinstance(before, str) else ""
    return value.startswith("refused@") and value.startswith(f"refused@{host.refused_key(team, change_id)}:")
