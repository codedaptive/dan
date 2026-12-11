"""parse_cputime: ps's CPU time in seconds, for codeteam_hang.parse_cputime."""

from __future__ import annotations

host: object  # a live view of share/codeteam_hang.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_hang's behalf


def parse_cputime(text: str) -> float:
    """Read ps's [[dd-]hh:]mm:ss[.ss] CPU time in seconds."""
    days, sep, clock = text.strip().rpartition("-")
    seconds = 0.0
    for part in clock.split(":"):
        seconds = seconds * 60 + float(part)
    return seconds + (int(days) * 86400 if sep else 0)
