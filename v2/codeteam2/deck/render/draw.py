"""Draws rows on a curses screen."""
from ._colour_attrs import _colour_attrs
from ._placements import _placements
from .render import Row


def draw(stdscr, rows: list[Row]) -> None:
    """Draw full-width rows with the terminal's palette, skipping only its bottom-right cell. Motion's `~` words
    are not colours and are skipped, so tagged rows draw as their still frame."""
    import curses
    attrs = _colour_attrs(curses)
    height, width = stdscr.getmaxyx()
    stdscr.erase()
    for y, x, text, colour in _placements(rows, height, width):
        attr = curses.A_NORMAL
        for word in (colour or "").split():
            if not word.startswith("~"):
                attr |= attrs[word]
        stdscr.addstr(y, x, text, attr)
    stdscr.refresh()
