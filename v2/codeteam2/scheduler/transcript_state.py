"""A transcript's turn state and last [codeteam] prompt epoch."""
from .transcript_scan import _transcript_scan


def transcript_state(path, tail=400_000):
    """Turn state and last [codeteam] prompt epoch (or None), scanned from the transcript tail."""
    return _transcript_scan(path, tail)[:2]
