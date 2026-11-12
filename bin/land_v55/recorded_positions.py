from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def recorded_positions(path: Path) -> dict[str, str] | None:
    """The record's refs, or None when the file is missing, unreadable or not shaped {"refs": {ref: sha}}."""
    try:
        record = host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    refs = record.get("refs") if isinstance(record, dict) else None
    if isinstance(refs, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in refs.items()):
        return refs
    return None
