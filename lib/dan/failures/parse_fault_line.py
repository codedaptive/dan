from __future__ import annotations

import json
import re
from datetime import datetime

from dan.model.fault_record import FaultRecord


def parse_fault_line(line: str) -> FaultRecord | None:
    try:
        data = json.loads(line)
        if not isinstance(data, dict):
            return None
        if not all(isinstance(data.get(key), str) for key in ("time", "tool", "version", "reason", "folder")):
            return None
        minutes = data.get("minutes_lost")
        if type(minutes) not in (int, float):
            return None
        stamp = data["time"]
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp):
            return None
        identity = data.get("id")
        return FaultRecord(datetime.fromisoformat(stamp[:-1] + "+00:00").timestamp(), data["tool"], data["version"],
                           data["reason"], data["folder"], minutes, id=identity if isinstance(identity, str) else None)
    except (ValueError, RecursionError):
        return None
