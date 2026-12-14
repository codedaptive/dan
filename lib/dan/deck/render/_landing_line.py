"""A team's landing queue as one row: `queue: 3 for review (oldest 2d4h) · 1 held · promoted 12m ago`."""
from dan.timefmt.duration import duration

from ._c import _c
from ._fit import _fit
from ._g import _g
from ._num import _num


def _landing_line(landing, width):
    """The review count is amber and the held count salmon when above zero; the rest is dim. The count is kept
    whole; when the width is short the oldest wait goes first, then the promote age, then held, each whole or absent."""
    waiting, held, promoted = (_num(landing.get(k)) for k in ("review_waiting", "held", "promoted_age_s"))
    oldest = f" (oldest {duration(_num(landing.get('review_oldest_s')))})" if waiting else ""
    return _fit([(_c("queue: ", "dim") + _c(_g(waiting), "amber" if waiting else "dim") + _c(" for review", "dim"), 0),
                 (_c(oldest, "dim") if oldest else [], 3),
                 (_c(" · ", "dim") + _c(f"{_g(held)} held", "salmon" if held else "dim"), 1),
                 (_c(" · promoted " + (f"{duration(promoted)} ago" if promoted is not None else "?"), "dim"), 2)], width)
