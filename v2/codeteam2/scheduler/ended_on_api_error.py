"""ended_on_api_error: a transcript whose last answer is Claude Code's API error record (SPEC-api-retry-wait §3.1)."""
import json

# _tail_lines is read on the package at call time, as last_epoch.py does.
from .. import scheduler as _pkg


def ended_on_api_error(path, tail=400_000) -> bool:
    """True when the transcript tail's last `assistant` record has `isApiErrorMessage: true`."""
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") == "assistant":
            return r.get("isApiErrorMessage") is True
    return False
