"""aware_time: a recorded or given ISO 8601 time as an aware datetime."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def aware_time(value: object) -> dt.datetime | None:
    """value as an aware datetime, a naive one taken as local time; None when it is not an ISO 8601 str."""
    try:
        return host.dt.datetime.fromisoformat(value).astimezone()
    except (TypeError, ValueError):
        return None
