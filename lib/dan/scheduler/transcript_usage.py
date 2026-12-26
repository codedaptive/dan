"""A transcript's last record, context size and last [codeteam] prompt."""
from dan.timefmt.epoch import epoch
from dan.transcripts.read_tail import read_tail
from dan.transcripts.tail import decoded

from .transcript_scan import _transcript_scan


def transcript_usage(files, path, tail=400_000):
    """(epoch of the transcript's last record, context tokens of its last assistant turn, epoch of its last
    [codeteam] prompt); None for what the tail does not show. Context = input + cache read + cache creation tokens
    of the last assistant message: what the next turn re-reads."""
    lines = read_tail(files, path, tail)
    if lines is None:
        return None, 0, None
    last, ctx = None, None
    for r in decoded(reversed(lines)):
        if last is None and r.get("timestamp"):
            last = epoch(r["timestamp"])
        if ctx is None and r.get("type") == "assistant" and not r.get("isSidechain"):
            u = (r.get("message") or {}).get("usage") or {}
            if u:
                ctx = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                       "cache_creation_input_tokens"))
        if last is not None and ctx is not None:
            break
    return last, ctx or 0, _transcript_scan(files, path, tail)[1]
