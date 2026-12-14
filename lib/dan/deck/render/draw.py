"""Draws rows on a curses screen."""
from dan.ports.deck import Screen, Terminal

from ..model.row import Row
from ._colour_attrs import _colour_attrs
from ._placements import _placements


def draw(curses: Terminal, stdscr: Screen, rows: list[Row]) -> None:
    """Draw full-width rows with the terminal's palette, skipping only its bottom-right cell. Motion's `~` words
    are not colours and are skipped, so tagged rows draw as their still frame."""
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
