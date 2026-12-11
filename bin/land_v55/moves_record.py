from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def moves_record(path: Path) -> dict:
    """MOVES_FILE's JSON object, the one reader of that record. A missing or unreadable file, text that is not JSON,
    and JSON that is not an object all read as {}, with no exception for those cases, so a damaged record is replaced
    or removed by a later pass instead of stopping it. A missing file is not read at all."""
    if not path.is_file():
        return {}
    try:
        record = host.json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}
