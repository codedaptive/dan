"""Count skipped tests across pytest summaries in a zone run."""
import re

from dan.model.strip_colour import lane_strip_colour

_STATS = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")
_SKIPPED = re.compile(r"\b(\d+) skipped\b")


def read_skipped_count(lines: list[str]) -> int:
    """Sum the skipped counts from every pytest leg."""
    total = 0
    for line in lines:
        if stats := _STATS.match(lane_strip_colour(line)):
            total += sum(int(count) for count in _SKIPPED.findall(stats[1]))
    return total
