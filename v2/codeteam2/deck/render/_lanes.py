"""A team's lanes running against its cap: pips and the count."""
from ._c import _c
from ._g import _g
from ._num import _num
from ._tag import _tag


def _pips(value, maximum, cells, colour, tag=None):
    # Lanes only: a count against its cap as segment pips scaled to cells, six in a fleet cell and ten in a team
    # box. An unreadable gauge is `?` and carries no tag, since there is no value to ease.
    if _num(value) is None or _num(maximum) is None or maximum <= 0:
        return _c("?", "amber")
    on = 0 if value <= 0 else max(1, min(cells, round(value / maximum * cells)))
    return _tag(_c("▰" * on, colour) + _c("▱" * (cells - on), "faint"), tag)


def _lanes(t, cells, tag):
    lanes, cap = _num(t.get("lanes_running")), _num(t.get("cap"))
    colour = "salmon" if lanes is not None and cap is not None and lanes > cap else "blue"
    return _pips(lanes, cap, cells, colour, tag) + _c(f" {_g(lanes)}/{_g(cap)}", colour if colour == "salmon" else "dim")
