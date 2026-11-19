from __future__ import annotations

# Imported directly, not through host: re is the standard library, and share/ is on sys.path (bin/codeteam-land puts
# it there before bind), so a test can load this file with no host.
import re

from codeteam_vitest_failures import vitest_failures
from lane_strip_colour import lane_strip_colour

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The log lines that say what ran and how it ended: cargo's "Running <binary>" and "test result:", XCTest's
# "Executed N tests", pytest's "N passed" and "N failed", and vitest's "Test Files" and "Tests" summaries (whose
# counts may be only skipped or todo).
_SUMMARY = re.compile(r"^\s*Running |test result:|Executed \d+ tests?|\b\d+ (passed|failed)\b|^\s*(Test Files|Tests)\s+\d")


def zit_log_lines(text: str, failed: bool) -> list[str]:
    """The summary lines of a test log's colour-stripped text, each stripped, in order; then, when the run failed, a
    `failing: <file>` line for each test file vitest names as failing, once each, in order of first appearance."""
    lines = [line.strip() for line in lane_strip_colour(text).splitlines() if _SUMMARY.search(line)]
    if failed:
        lines += [f"failing: {file}" for file in dict.fromkeys(file for file, _ in vitest_failures(text))]
    return lines
