"""lane_vitest_summary: the counts of one vitest `Test Files` or `Tests` summary line.

vitest ends a run with `Test Files  3 failed | 258 passed | 15 skipped (276)` and `Tests  ...` in the same shape. A
count's words are everything after its number (`3 expected fail`), so a status vitest adds needs no change here.
"""
import re

from dan.failures.strip_colour import lane_strip_colour

# The label, then one or more `<n> <words>` items joined by ` | `, then ` (<total>)`.
_LINE = re.compile(r"(Test Files|Tests)\s+(\d+ [A-Za-z]+(?: [A-Za-z]+)*(?: \| \d+ [A-Za-z]+(?: [A-Za-z]+)*)*) \(\d+\)")


def lane_vitest_summary(line: str) -> tuple[str, dict[str, int]] | None:
    """(label, {words: count}) when line, colour stripped and whitespace stripped, is a whole vitest summary line; else None."""
    m = _LINE.fullmatch(lane_strip_colour(line).strip())
    if m is None:
        return None
    return m[1], {words: int(n) for n, words in (item.split(" ", 1) for item in m[2].split(" | "))}
