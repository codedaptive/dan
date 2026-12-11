"""lane_leg_ran: whether one pytest leg of zone-tool's test-one ran a test.

A leg that ran none is pytest's exit 5 (nothing collected, or every test deselected), or exit 0 with output that
lane_ran_no_tests reads as no test run (every test skipped, say). The leg's whole output is judged, by the same rule
zone-tool's record uses. test-one counts such a leg neither ok nor FAIL, except a leg whose tests a filter
deselected to none (lane_leg_no_run) when no pytest leg of the run ran a test: those FAIL.
"""
from lane_ran_no_tests import lane_ran_no_tests


def lane_leg_ran(rc: int, lines: list[str]) -> bool:
    """Whether the pytest leg that exited rc and printed lines ran a test."""
    return not (rc == 5 or (rc == 0 and lane_ran_no_tests(lines)))
