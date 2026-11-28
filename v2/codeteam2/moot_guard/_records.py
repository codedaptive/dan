"""A transcript's JSON records, read whole for the moot guard's checks."""
import json
from pathlib import Path


def _records(transcript):
    """The transcript's records (JSON objects) in file order; a line that does not parse is skipped, and a missing
    or unreadable file has none."""
    try:
        lines = Path(transcript).read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    records = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records
