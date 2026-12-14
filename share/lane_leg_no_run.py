"""lane_leg_no_run: whether a pytest leg of zone-tool's test-one ran no test because a filter deselected them all.

The planner planned the leg, so its tests were asked for: a filter (-k, -m) that leaves none of them may be a
mistake in the request; run_planned decides over the whole run whether it is (only when no pytest leg ran a test). A
leg that ran nothing for another reason is never one: it collected nothing, every test was skipped, or a codeteam
selection deselected them: the kinds plugin's, as another group's tests (share/codeteam_kinds_pytest_select.py), or
the landing RIT step's CODETEAM_RIT_SELECTOR (tests/runtime/conftest.py). Each prints a line that also counts
"M deselected", so those lines are read first.
"""
import re

from dan.failures.strip_colour import lane_strip_colour

# A codeteam selection's line: the kinds plugin's "codeteam kinds: group integration: 0 selected, 4 deselected (...)",
# or the RIT selector's "CODETEAM_RIT_SELECTOR=picks: 0 selected, 3 deselected".
_SELECTION = re.compile(r"(?:codeteam kinds: group \S+|CODETEAM_RIT_SELECTOR=.*): \d+ selected, (\d+) deselected")
# pytest's stats line, `=` padding allowed: "3 deselected in 0.01s", "===== 2 deselected in 0.10s =====".
_STATS = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")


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
