"""The ALERTS box, newest first."""
from ._box import _box
from ._c import _c
from ._clock import _clock
from ._column import _column
from ._halted import NAME_CAP

RED_KINDS = ("blocked", "held", "heartbeat", "stalled", "child_finished", "disk_low")


def _alerts(alerts, width, limit=None):
    if not alerts:
        return []
    shown = alerts if limit is None else alerts[:limit]
    rows = []
    for a in shown:
        colour = "salmon" if a.get("kind") in RED_KINDS else "amber"
        rows.append(_c("▲ ", colour) + _c(_clock(a.get("since")), "faint") + _c(" ")
                    + _column(_c(a.get("team") or "?", "dim"), NAME_CAP + 1) + _c(a.get("text") or a.get("kind") or "?", colour))
    right = _c("newest first", "dim")
    if len(shown) < len(alerts):
        right += _c(f" · +{len(alerts) - len(shown)} more", "dim")
    return _box(_c("ALERTS", "amber bold"), rows, width, "amber", right)
