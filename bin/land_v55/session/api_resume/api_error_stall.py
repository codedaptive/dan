from __future__ import annotations

from dan.program.transcripts import read_tail
from dan.timefmt.epoch import iso_epoch

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def api_error_stall(transcript, tail_bytes=262144):
    """(error, epoch) when the transcript's last user/assistant entry is an API error, else None."""
    for line in reversed(read_tail(transcript, tail_bytes) or []):
        if '"type":"user"' not in line and '"type":"assistant"' not in line \
                and '"type": "user"' not in line and '"type": "assistant"' not in line:
            continue
        try:
            d = host.json.loads(line)
        except ValueError:
            continue
        if d.get("type") not in ("user", "assistant"):
            continue
        if d.get("type") == "assistant" and d.get("isApiErrorMessage"):
            ts = d.get("timestamp", "")
            try:
                when = iso_epoch(ts, expand_z=True)
            except ValueError:
                when = host.time.time()
            return (d.get("error") or "api error", when)
        return None
    return None
