"""last_promote: when the newest Stage 7 promote was."""
import json
from pathlib import Path


def last_promote(land_dir):
    """The time of the newest Stage 7 promote, from its row in land/landed.log ({"time", "promote", "to"}; rows are
    appended in order), or 0 when none is recorded."""
    import datetime as dt
    try:
        lines = Path(land_dir, "landed.log").read_text().splitlines()
    except OSError:
        return 0.0
    for line in reversed(lines):
        if '"promote"' not in line:
            continue
        try:
            return dt.datetime.fromisoformat(json.loads(line)["time"]).timestamp()
        except (ValueError, KeyError, TypeError):
            continue
    return 0.0
