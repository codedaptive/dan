"""A rounded box around body rows, with a title and an optional caption on its top edge."""
from ._c import _c
from ._cut import _cut
from ._len import _len
from ._pad import _pad

# A title gives way to its box's caption down to this many cells, enough to recognise the box.
TITLE_FLOOR = 8


def _box(title, rows, width, colour="edge", right=None):
    # Corners, the spaces around title and caption and one rule cell take 9 columns (7 without a caption).
    # The caption carries the box's state, so the title gives way first, down to TITLE_FLOOR cells;
    # only then is the caption cut.
    if right:
        title = _cut(title, max(min(_len(title), TITLE_FLOOR), width - 9 - _len(right)))
        right = _cut(right, width - 9 - _len(title))
    else:
        title = _cut(title, width - 7)
    tail = _c(" ") + right + _c(" ") if right else []
    head = _c("╭─ ", colour) + title + _c(" ")
    top = head + _c("─" * max(0, width - _len(head) - _len(tail) - 2), colour) + tail + _c("─╮", colour)
    body = [_c("│ ", colour) + _pad(row, width - 4) + _c(" │", colour) for row in rows]
    return [top] + body + [_c("╰" + "─" * max(0, width - 2) + "╯", colour)]
