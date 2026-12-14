"""Elapsed seconds for alerts and compact deck timers."""


def age(seconds):
    seconds = int(seconds)
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m" if seconds >= 3600 else \
        f"{seconds // 60}m{seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def timer(s):
    """m:ss below one hour, hours and minutes above, ? for missing input."""
    if s is None:
        return "?"
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}h{s % 3600 // 60:02d}"


def duration(s):
    """A nonnegative deck age with whole minutes below an hour and days above 24 hours."""
    if s is None:
        return "?"
    s = max(int(s), 0)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return age(s)
    return f"{s // 86400}d{s % 86400 // 3600}h"
