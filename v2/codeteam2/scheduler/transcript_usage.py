"""A transcript's last record, context size and last [codeteam] prompt."""
import datetime as dt

# _tail_lines is read on the package at call time: test_deck_cache.py's patch of
# codeteam2.scheduler._tail_lines must catch any reread.
from .. import scheduler as _pkg
from .transcript_scan import _transcript_scan


def transcript_usage(path, tail=400_000):
    """(epoch of the transcript's last record, context tokens of its last assistant turn, epoch of its last
    [codeteam] prompt); None for what the tail does not show. Context = input + cache read + cache creation tokens
    of the last assistant message: what the next turn re-reads."""
    import json
    lines = _pkg._tail_lines(path, tail)
    if lines is None:
        return None, 0, None
    last, ctx = None, None
    for line in reversed(lines):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if last is None and r.get("timestamp"):
            try:
                last = dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
            except (ValueError, AttributeError):
                pass
        if ctx is None and r.get("type") == "assistant":
            u = (r.get("message") or {}).get("usage") or {}
            if u:
                ctx = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                       "cache_creation_input_tokens"))
        if last is not None and ctx is not None:
            break
    return last, ctx or 0, _transcript_scan(path, tail)[1]
