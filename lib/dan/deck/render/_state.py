"""A session's state glyph, word, colour and age."""
from dan.timefmt.duration import duration

from ._num import _num


def _state(s, now):
    h, f = s.get("herdr") or {}, s.get("flags") or {}
    status = h.get("status") or "?"
    since = _num(h.get("since"))
    age = duration(now - since) if since is not None else "?"
    if status == "blocked":
        blocked = _num(f.get("blocked_for_s"))
        return "■", "blocked", "salmon", duration(blocked) if blocked is not None else age
    if f.get("between_turns"):
        return "◐", "between", "sky", age
    glyph, word, colour = {"working": ("●", "working", "green"), "idle": ("○", "idle", "dim"),
                           "done": ("✓", "done", "green"), "error": ("✗", "error", "salmon"),
                           "absent": ("·", "ended", "faint")}.get(status, ("?", "?", "amber"))
    return glyph, word, colour, age
