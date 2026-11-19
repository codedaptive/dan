"""lane_count_lines: the test-count lines zone-tool keeps in a test record's "counts"."""
import re

from lane_strip_colour import lane_strip_colour

# Test-count lines from swift test / xcodebuild / cargo test / pytest, and vitest's `Test Files` and `Tests` summaries.
_COUNTS = re.compile(r"Executed [0-9]+ tests?|test result:|Test Suite .* (passed|failed)|[0-9]+ (passed|failed)|tests? (passed|failed)", re.I)
_VITEST = re.compile(r"^\s*(Test Files|Tests)\s+\d")
# How many count lines a record keeps: the last ones, which are the run's final summaries.
_KEEP = 6


def lane_count_lines(lines: list[str]) -> list[str]:
    """The last _KEEP of lines, colour stripped and whitespace kept, that are a count line, in order."""
    plain = (lane_strip_colour(line) for line in lines)
    return [line for line in plain if _COUNTS.search(line) or _VITEST.match(line)][-_KEEP:]
