"""CPU time in ps listings."""


def parse_cputime(text: str) -> float:
    """Read ps's [[dd-]hh:]mm:ss[.ss] CPU time in seconds."""
    days, sep, clock = text.strip().rpartition("-")
    seconds = 0.0
    for part in clock.split(":"):
        seconds = seconds * 60 + float(part)
    return seconds + (int(days) * 86400 if sep else 0)
