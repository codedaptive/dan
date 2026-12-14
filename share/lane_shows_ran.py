"""lane_shows_ran: whether one line of a test run's output shows a test ran.

lane_ran_no_tests asks it of every line of a run, colour stripped; any line that shows a run outweighs every
no-tests signal. A vitest "Test Files" summary is never evidence that a test ran: its "1 passed" counts a file whose
tests may all be skipped or todo.
"""
import re

from dan.failures.vitest_summary import lane_vitest_summary

# A test ran: a count above 0 passed, failed, xfailed or xpassed (cargo's and pytest's summaries, and vitest's Tests
# summaries), XCTest's "Executed N tests" or Swift Testing's "Test run with N tests", each with N of 1 or more.
# pytest's "error" is not here: an error exits nonzero, so FAIL decides it.
_RAN = re.compile(r"\b[1-9]\d* (passed|failed|xfailed|xpassed)\b|\bExecuted [1-9]\d* tests?\b")
_SWIFT_TESTING_RAN = re.compile(r"\bTest run with [1-9]\d* tests?\b")
# test-one's summary, printed only after at least one leg counted (ok or FAIL), whatever its counts.
_TEST_ONE_RAN = re.compile(r"test-one: \d+ legs ok, \d+ failed\b.*")


def lane_shows_ran(line: str) -> bool:
    """A _RAN or _SWIFT_TESTING_RAN count or a test-one summary, outside a vitest Test Files summary."""
    stripped = line.strip()
    if _TEST_ONE_RAN.fullmatch(stripped):
        return True
    vitest = lane_vitest_summary(stripped)
    if vitest is not None and vitest[0] == "Test Files":
        return False
    return bool(_RAN.search(line) or _SWIFT_TESTING_RAN.search(line))
