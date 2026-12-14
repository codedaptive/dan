"""Colour words to curses attributes, set up once per process."""
import functools

from .palette import palette


@functools.cache
def _colour_attrs(curses):
    """{colour word: curses attr}, set up once per process: draw runs on every refresh and key, and the frame
    loop reuses the same attrs."""
    curses.start_color()
    curses.use_default_colors()
    attrs = {}
    for pair, (word, colour) in enumerate(palette(curses.COLORS, curses).items(), 1):
        if colour < 0:
            attrs[word] = curses.A_DIM
        else:
            curses.init_pair(pair, colour, -1)
            attrs[word] = curses.color_pair(pair)
    attrs["bold"] = curses.A_BOLD
    return attrs
