"""lane_ran_no_tests: whether a test run's whole output says no test ran.

zone-tool records such a run as NO TESTS rather than PASS, and test-one's lane_leg_ran judges each pytest leg by the
same rule. One run holds several legs (zone.mk's ZONE_TEST runs test-one on $(ZONE), then on $(ZONE)/rust, which
usually finds no tests), so one empty leg never outweighs another that ran. Each line is judged with its colour codes
stripped (lane_strip_colour): vitest writes them between the tokens of its summaries. A vitest "Test Files" summary
is never evidence that a test ran: its "1 passed" counts a file whose tests may all be skipped or todo.
"""
import re

from lane_strip_colour import lane_strip_colour
from lane_vitest_summary import lane_vitest_summary

# A test ran: a count above 0 passed, failed, xfailed or xpassed (cargo's and pytest's summaries, and vitest's Tests
# summaries), or XCTest's "Executed N tests" with N of 1 or more. pytest's "error" is not here: an error exits nonzero,
# so FAIL decides it. A vitest Test Files summary never counts (_shows_ran skips it): it counts files, not tests.
_RAN = re.compile(r"\b[1-9]\d* (passed|failed|xfailed|xpassed)\b|\bExecuted [1-9]\d* tests?\b")
# test-one's summary after at least one test file ran, whatever its counts.
_TEST_ONE_RAN = re.compile(r"test-one: \d+ passed, \d+ failed\b.*")
# test-one's line for a target that held no test.
_TEST_ONE_EMPTY = re.compile(r"test-one: .+: no tests")
# cargo's summary of a test binary that ran nothing.
_CARGO_ZERO = re.compile(r"\b0 passed; 0 failed\b")
# pytest's stats line, `=` padding allowed: "89 skipped in 1.20s",
# "===== 3 skipped, 2 deselected, 1 warning in 0.10s =====".
_STATS = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")
# The counts a vitest Test Files or Tests summary holds when no test ran: "Tests  5 skipped (5)",
# "Tests  2 skipped | 1 todo (3)", "Test Files  2 skipped (2)".
_VITEST_NOT_RUN = {"skipped", "todo"}


def _no_tests_signal(line: str) -> bool:
    """test-one's "<dir>: no tests", pytest's "no tests ran", vitest's "No test files found", a cargo "test result:"
    line reading "0 passed; 0 failed", a pytest stats line that counts skipped tests, or a vitest Test Files or Tests
    summary that counts only skipped and todo."""
    stripped = line.strip()
    if _TEST_ONE_EMPTY.fullmatch(stripped) or "no tests ran" in line or "No test files found" in line:
        return True
    if "test result:" in line and _CARGO_ZERO.search(line):
        return True
    vitest = lane_vitest_summary(stripped)
    if vitest is not None and set(vitest[1]) <= _VITEST_NOT_RUN:
        return True
    stats = _STATS.match(stripped)
    return bool(stats) and "skipped" in {item.split()[1] for item in stats.group(1).split(", ")}


def _shows_ran(line: str) -> bool:
    """A _RAN count or a test-one summary, outside a vitest Test Files summary: "Test Files  1 passed (1)" counts
    files whose tests may all be skipped or todo."""
    stripped = line.strip()
    if _TEST_ONE_RAN.fullmatch(stripped):
        return True
    vitest = lane_vitest_summary(stripped)
    return not (vitest is not None and vitest[0] == "Test Files") and bool(_RAN.search(line))


def lane_ran_no_tests(lines: list[str]) -> bool:
    """True when no line shows a test ran and at least one line is a no-tests signal, each line colour stripped."""
    plain = [lane_strip_colour(line) for line in lines]
    if any(_shows_ran(line) for line in plain):
        return False
    return any(_no_tests_signal(line) for line in plain)
