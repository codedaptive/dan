"""parse_etime: seconds in a ps etime."""


def parse_etime(text):
    """Seconds in a ps etime: MM:SS, HH:MM:SS or D-HH:MM:SS."""
    days, _, clock = text.rpartition("-")
    seconds = 0
    for part in clock.split(":"):
        seconds = seconds * 60 + int(part)
    return int(days or 0) * 86400 + seconds
