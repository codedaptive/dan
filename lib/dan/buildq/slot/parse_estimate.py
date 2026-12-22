import re


_SIZE = re.compile(
    r"^size: this proof .*\babout (?:(\d+) s|(\d+(?:\.\d+)?) min) by their stored durations\b",
    re.MULTILINE,
)


def parse_estimate(text: str) -> float | None:
    match = _SIZE.search(text)
    if not match:
        return None
    seconds, minutes = match.groups()
    return float(seconds) / 60 if seconds is not None else float(minutes)
