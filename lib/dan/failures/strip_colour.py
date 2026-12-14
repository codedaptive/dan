"""lane_strip_colour: a test log's text without its terminal colour codes.

A run from a terminal (vitest's, say) writes ANSI CSI sequences between its tokens, so a summary line such as
`Tests  5 passed (5)` only matches its pattern once they are gone.
"""
import re

# A CSI sequence (ECMA-48): ESC [, parameter bytes 0x30-0x3F (digits, `:;<=>?`), intermediate bytes 0x20-0x2F, one
# final byte 0x40-0x7E.
_CSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def lane_strip_colour(text: str) -> str:
    """text with every ANSI CSI sequence removed and everything else kept."""
    # Removing an inner escape can join the two halves of another CSI sequence.
    while True:
        stripped, count = _CSI.subn("", text)
        if not count:
            return stripped
        text = stripped
