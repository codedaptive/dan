import sys
from typing import TextIO


def is_terminal(stream: TextIO | None = None) -> bool:
    return (sys.stdin if stream is None else stream).isatty()
