"""A duration in seconds as `45s`, `12m`, `3h05m` or `2d4h`; `?` when unread."""
from ._num import _num


def _dur(s):
    s = _num(s)
    if s is None:
        return "?"
    s = max(int(s), 0)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return f"{s // 3600}h{s % 3600 // 60:02d}m"
    return f"{s // 86400}d{s % 86400 // 3600}h"
