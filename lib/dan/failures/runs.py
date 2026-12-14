"""Recognize executed, skipped and deselected tests in runner output."""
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


def lane_leg_ran(rc: int, lines: list[str]) -> bool:
    """Whether the pytest leg that exited rc and printed lines ran a test."""
    return not (rc == 5 or (rc == 0 and lane_ran_no_tests(lines)))


# A codeteam selection's line: the kinds plugin's "codeteam kinds: group integration: 0 selected, 4 deselected (...)",
# or the RIT selector's "CODETEAM_RIT_SELECTOR=picks: 0 selected, 3 deselected".
_SELECTION = re.compile(r"(?:codeteam kinds: group \S+|CODETEAM_RIT_SELECTOR=.*): \d+ selected, (\d+) deselected")
# pytest's stats line, `=` padding allowed: "3 deselected in 0.01s", "===== 2 deselected in 0.10s =====".


def _deselected(line: str) -> int:
    """The deselected count of a pytest stats line; 0 for any other line."""
    stats = _STATS.match(line.strip())
    if not stats:
        return 0
    return sum(int(count) for count, word in (item.split() for item in stats.group(1).split(", ")) if word == "deselected")


def lane_leg_no_run(rc: int, lines: list[str]) -> bool:
    """Whether the pytest leg that exited rc and printed lines had every collected test deselected by a filter:
    exit 5 and a stats line counting deselected tests, with no codeteam selection line that deselected any."""
    if rc != 5:
        return False
    plain = [lane_strip_colour(line) for line in lines]
    if any((chosen := _SELECTION.search(line)) and int(chosen.group(1)) > 0 for line in plain):
        return False
    return any(_deselected(line) > 0 for line in plain)
