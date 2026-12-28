import re

from dan.failures.strip_colour import lane_strip_colour
from dan.failures.vitest_summary import lane_vitest_summary

_STATS = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")
_SKIPPED = re.compile(r"\b(\d+) skipped\b")


def read_skipped_count(lines: list[str]) -> int:
    total = 0
    for line in lines:
        if stats := _STATS.match(lane_strip_colour(line)):
            total += sum(int(count) for count in _SKIPPED.findall(stats[1]))
        elif (vitest := lane_vitest_summary(line)) and vitest[0] == "Tests":
            total += vitest[1].get("skipped", 0)
    return total
