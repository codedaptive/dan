"""Display a supplied wall-clock reading without choosing a timezone or reading the clock."""
from time import struct_time


def clock_text(when: struct_time, seconds: bool = False) -> str:
    short = f"{when.tm_hour:02d}:{when.tm_min:02d}"
    return f"{short}:{when.tm_sec:02d}" if seconds else short
