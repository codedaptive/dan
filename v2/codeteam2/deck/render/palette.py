"""Colour words to terminal colours."""

# Xterm 256-colour indices approximate Flightdeck's pastel roles and muted borders.
PALETTE = {"coral": 173, "purple": 183, "teal": 80, "blue": 111, "green": 114, "sky": 117,
           "amber": 221, "salmon": 210, "dim": 243, "edge": 241, "faint": 238, "orange": 215,
           "pulse2": 72, "pulse3": 65}


def palette(colours: int) -> dict[str, int]:
    """Xterm pastels when available; basic curses colours and attribute-only greys otherwise."""
    if colours >= 256:
        return dict(PALETTE)
    import curses
    return {"coral": curses.COLOR_RED, "purple": curses.COLOR_MAGENTA, "teal": curses.COLOR_CYAN,
            "blue": curses.COLOR_BLUE, "green": curses.COLOR_GREEN, "sky": curses.COLOR_CYAN,
            "amber": curses.COLOR_YELLOW, "salmon": curses.COLOR_RED, "dim": -1, "edge": -1, "faint": -1,
            "orange": curses.COLOR_YELLOW, "pulse2": curses.COLOR_GREEN, "pulse3": -1}
