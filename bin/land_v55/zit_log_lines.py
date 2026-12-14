from __future__ import annotations

# Imported directly: they are not in bin/codeteam-land's namespace, and it puts share/ on sys.path before bind.
from dan.failures.failing_files import lane_failing_files
from dan.failures.strip_colour import lane_strip_colour
from dan.failures.vitest_summary import lane_vitest_summary

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The log lines that say what ran and how it ended: cargo's "Running <binary>" and "test result:", XCTest's
# "Executed N tests", Swift Testing's "Test run with N tests", pytest's "N passed" and "N failed"; vitest's
# summaries are lane_vitest_summary's.
_SUMMARY = r"^\s*Running |test result:|Executed \d+ tests?|Test run with \d+ tests?\b|\b\d+ (passed|failed)\b"


def zit_log_lines(text: str, failed: bool) -> list[str]:
    """The summary lines of a test log's colour-stripped text, each stripped, in order; then, when the run failed, a
    `failing: <file>` line for each test file vitest names as failing (lane_failing_files)."""
    lines = [line.strip() for line in lane_strip_colour(text).splitlines()
             if host.re.search(_SUMMARY, line) or lane_vitest_summary(line) is not None]
    if failed:
        lines += [f"failing: {file}" for file in lane_failing_files(text)]
    return lines
