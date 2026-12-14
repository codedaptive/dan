"""lane_count_lines: the test-count lines zone-tool keeps in a test record's "counts"."""
import re

from dan.failures.strip_colour import lane_strip_colour
from dan.failures.vitest_summary import lane_vitest_summary

# Test-count lines from swift test (XCTest and Swift Testing) / xcodebuild / cargo test / pytest, and test-one's summary
# ("<n> legs ok, <m> failed", kept by its "<m> failed"), which counts legs, not tests.
# dan.failures.vitest_summary reads vitest counts.
_COUNTS = re.compile(r"Executed [0-9]+ tests?|Test run with [0-9]+ tests?|test result:|Test Suite .* (passed|failed)|[0-9]+ (passed|failed)|tests? (passed|failed)", re.I)
# How many count lines a record keeps: the last ones, which are the run's final summaries.
_KEEP = 6


def lane_count_lines(lines: list[str]) -> list[str]:
    """The last _KEEP of lines, colour stripped and whitespace kept, that are a count line, in order."""
    plain = (lane_strip_colour(line) for line in lines)
    return [line for line in plain if _COUNTS.search(line) or lane_vitest_summary(line) is not None][-_KEEP:]
