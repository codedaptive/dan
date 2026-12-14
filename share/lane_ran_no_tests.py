"""lane_ran_no_tests: whether a test run's whole output says no test ran.

zone-tool records such a run as NO TESTS rather than PASS, except a green cargo run with 0 passed and more than 0
filtered out: that is FAIL ("cargo ran no test: N filtered out") unless CODETEAM_RIT_SELECTOR is set
or the run's group is not unit (zone/zone_tool/cargo_filtered_none.py). test-one's lane_leg_ran judges each pytest leg by the same rule. One run
holds several legs (zone.mk's ZONE_TEST runs test-one on $(ZONE), then on $(ZONE)/rust, which usually finds no
tests), so one empty leg never outweighs another that ran. Each line is judged with its colour codes stripped
by dan.failures.strip_colour. Vitest inserts them between summary tokens. lane_shows_ran decides whether a line
shows a test ran: a count above 0 from pytest, cargo, vitest's Tests summary, XCTest or Swift Testing, or a test-one
summary.
"""
import re

from lane_shows_ran import lane_shows_ran
from dan.failures.strip_colour import lane_strip_colour
from dan.failures.vitest_summary import lane_vitest_summary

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


def lane_ran_no_tests(lines: list[str]) -> bool:
    """True when no line shows a test ran and at least one line is a no-tests signal, each line colour stripped."""
    plain = [lane_strip_colour(line) for line in lines]
    if any(lane_shows_ran(line) for line in plain):
        return False
    return any(_no_tests_signal(line) for line in plain)
