"""A session's state glyph, word, colour and age."""
from ._dur import _dur
from ._num import _num


def _state(s, now):
    h, f = s.get("herdr") or {}, s.get("flags") or {}
    status = h.get("status") or "?"
    since = _num(h.get("since"))
    age = _dur(now - since) if since is not None else "?"
    if status == "blocked":
        return "■", "blocked", "salmon", _dur(f.get("blocked_for_s")) if _num(f.get("blocked_for_s")) is not None else age
    if f.get("between_turns"):
        return "◐", "between", "sky", age
    glyph, word, colour = {"working": ("●", "working", "green"), "idle": ("○", "idle", "dim"),
                           "done": ("✓", "done", "green"), "absent": ("·", "ended", "faint")}.get(status, ("?", "?", "amber"))
    return glyph, word, colour, age
