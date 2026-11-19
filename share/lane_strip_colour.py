"""lane_strip_colour: a test log's text without its terminal colour codes.

A run from a terminal (vitest's, say) writes ANSI CSI sequences between its tokens, so a summary line such as
`Tests  5 passed (5)` only matches its pattern once they are gone.
"""
import re

# A CSI sequence: ESC [, parameter bytes, intermediate bytes, one final byte (ECMA-48).
_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


def lane_strip_colour(text: str) -> str:
    """text with every ANSI CSI sequence removed and everything else kept."""
    return _CSI.sub("", text)
