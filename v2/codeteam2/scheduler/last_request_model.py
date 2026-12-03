"""last_request_model: the model of a transcript's last API request (SPEC-api-retry-wait §3.5)."""
import json

# _tail_lines is read on the package at call time, as last_epoch.py does.
from .. import scheduler as _pkg


def last_request_model(path, tail=400_000):
    """`params.model` of the last `api-request` record in the transcript tail, whatever follows it, or None."""
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") == "api-request":
            return (r.get("params") or {}).get("model")
    return None
