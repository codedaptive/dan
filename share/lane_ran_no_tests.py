"""lane_ran_no_tests: whether a test run's whole output says no test ran.

zone-tool records such a run as NO TESTS rather than PASS, and test-one's lane_leg_ran judges each pytest leg by the
same rule. One run holds several legs (zone.mk's ZONE_TEST runs test-one on $(ZONE), then on $(ZONE)/rust, which
usually finds no tests), so one empty leg never outweighs another that ran. Each line is judged with its colour codes
stripped (lane_strip_colour): vitest writes them between the tokens of its summaries.
"""
import importlib.util
import re
from pathlib import Path

# Loaded by path: tests load this module by path, with share/ not on sys.path.
_strip_spec = importlib.util.spec_from_file_location("lane_strip_colour",
                                                     Path(__file__).resolve().with_name("lane_strip_colour.py"))
_strip_module = importlib.util.module_from_spec(_strip_spec)
_strip_spec.loader.exec_module(_strip_module)
lane_strip_colour = _strip_module.lane_strip_colour

# A test ran: a count above 0 passed, failed, xfailed or xpassed (cargo's, pytest's and vitest's summaries), or
# XCTest's "Executed N tests" with N of 1 or more. pytest's "error" is not here: an error exits nonzero, so FAIL
# decides it.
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
# vitest's Tests summary when every test was skipped or todo: "Tests  5 skipped (5)", "Tests  2 skipped | 1 todo (3)".
_VITEST_SKIPPED = re.compile(r"Tests\s+\d+ (skipped|todo)(?: \| \d+ (skipped|todo))* \(\d+\)")


def _no_tests_signal(line: str) -> bool:
    """test-one's "<dir>: no tests", pytest's "no tests ran", vitest's "No test files found", a cargo "test result:"
    line reading "0 passed; 0 failed", a pytest stats line that counts skipped tests, or a vitest Tests summary that
    counts only skipped and todo tests."""
    stripped = line.strip()
    if _TEST_ONE_EMPTY.fullmatch(stripped) or "no tests ran" in line or "No test files found" in line:
        return True
    if "test result:" in line and _CARGO_ZERO.search(line):
        return True
    if _VITEST_SKIPPED.fullmatch(stripped):
        return True
    stats = _STATS.match(stripped)
    return bool(stats) and "skipped" in {item.split()[1] for item in stats.group(1).split(", ")}


def lane_ran_no_tests(lines: list[str]) -> bool:
    """True when no line shows a test ran and at least one line is a no-tests signal, each line colour stripped."""
    plain = [lane_strip_colour(line) for line in lines]
    if any(_RAN.search(line) or _TEST_ONE_RAN.fullmatch(line.strip()) for line in plain):
        return False
    return any(_no_tests_signal(line) for line in plain)
