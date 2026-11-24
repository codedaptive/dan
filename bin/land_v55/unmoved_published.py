from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unmoved_published(record: dict) -> list[str]:
    """The zones a MOVES_FILE record marks as published and not moved (a value starting PUBLISHED_MARK), in record
    order."""
    return [zone for zone, value in record.items() if isinstance(value, str) and value.startswith(host.PUBLISHED_MARK)]
