"""The focus box's per-turn output trace and turns left."""
from ._c import _c
from ._len import _len
from ._num import _num
from .sparkline import SPARK


def _turns(s, width):
    """`turns ▁▂▃▅↓▁▃  ~24 turns left`: output tokens per turn scaled to the largest shown, `↓` for a compaction,
    the newest kept when width is short; turns left coloured by how few remain, left out without an estimate."""
    turns, left = s.get("turns"), _num(s.get("turns_left"))
    tail = [] if left is None else _c(f"  ~{left:.0f} turns left", "green" if left > 30 else "amber" if left > 15
                                      else "orange" if left > 5 else "salmon")
    if not isinstance(turns, list):
        return _c("turns ", "dim") + _c("?", "amber") + tail
    shown = [x for x in turns if _num(x) is not None or isinstance(x, dict) and x.get("compacted")]
    shown = shown[-max(1, width - 6 - _len(tail)):]
    if not shown:
        return _c("turns –", "dim") + tail
    top = max((_num(x) or 0 for x in shown), default=0)
    glyphs = [("↓", "sky") if isinstance(x, dict) else
              (SPARK[min(7, int(x / top * 7.999)) if top > 0 and x > 0 else 0], "blue") for x in shown]
    return _c("turns ", "dim") + glyphs + tail
