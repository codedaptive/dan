"""An eighth-block bar gauge between faint edges."""
from ._c import _c
from ._num import _num
from ._tag import _tag

# The partial cell of an eighth-block bar, one to seven eighths.
EIGHTHS = "▏▎▍▌▋▊▉"


def _bar(value, maximum, cells, colour, tag=None):
    """`▕` + cells eighth-block cells + `▏`: cells * 8 steps, any value above zero at least one eighth. The fill is
    in colour, the spaces and edges faint; `?` amber (untagged) when unreadable."""
    if _num(value) is None or _num(maximum) is None or maximum <= 0:
        return _c("?", "amber")
    full, part = divmod(0 if value <= 0 else max(1, min(cells * 8, round(value / maximum * cells * 8))), 8)
    fill = "█" * full + (EIGHTHS[part - 1] if part else "")
    return _tag(_c("▕", "faint") + _c(fill, colour) + _c(" " * (cells - len(fill)) + "▏", "faint"), tag)
