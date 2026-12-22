import sys
from typing import TextIO


def read_line(stream: TextIO | None = None) -> str:
    return (sys.stdin if stream is None else stream).readline().removesuffix("\n").removesuffix("\r")
