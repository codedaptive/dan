"""pending_request: a transcript ending on an unanswered API request (SPEC-api-retry-wait §1.2, §4.2)."""
import json

# _tail_lines is read on the package at call time, as last_epoch.py does.
from .. import scheduler as _pkg
from .last_epoch import _epoch


def pending_request(path, tail=400_000):
    """(epoch, params.model) of the transcript tail's last JSON record when it is an `api-request`, else None."""
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") != "api-request":
            return None
        return _epoch(r), (r.get("params") or {}).get("model")
    return None
