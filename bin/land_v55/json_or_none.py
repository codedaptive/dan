"""json_or_none: a file's JSON, or None when it cannot be read as JSON."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def json_or_none(path: Path) -> object:
    """path's JSON, or None when it is missing or does not parse."""
    try:
        return host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
