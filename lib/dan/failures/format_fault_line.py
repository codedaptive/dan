from __future__ import annotations

import json
from datetime import datetime, timezone

from dan.model.fault_record import FaultRecord


_MAX_BYTES = 2048
_FIELD_BYTES = 256


def _fit(fields: dict, key: str, fits, keep_tail: bool) -> None:
    value = fields[key]
    if fits(fields):
        return
    low, high = 0, len(value)
    while low < high:
        middle = (low + high) // 2
        fields[key] = value[len(value) - middle:] if keep_tail else value[:middle]
        if fits(fields):
            low = middle + 1
        else:
            high = middle
    kept = max(low - 1, 0)
    fields[key] = value[len(value) - kept:] if keep_tail else value[:kept]


def format_fault_line(record: FaultRecord, detail: str | None = None) -> str:
    fields = {
        "time": datetime.fromtimestamp(record.time, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "tool": record.tool,
        "version": record.version,
        "reason": record.reason,
        "folder": record.folder[-_MAX_BYTES:],
        "minutes_lost": record.minutes_lost,
    }
    if record.id is not None:
        fields["id"] = record.id
    fitted = ["tool", "version", "reason"]
    if detail is not None:
        fields["detail"] = detail
        fitted.append("detail")
    for key in fitted:
        _fit(fields, key, lambda f, k=key: len(json.dumps(f[k])) <= _FIELD_BYTES, keep_tail=False)
    _fit(fields, "folder", lambda f: len(json.dumps(f)) + 1 <= _MAX_BYTES, keep_tail=True)
    return json.dumps(fields) + "\n"
