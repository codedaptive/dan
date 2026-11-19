"""lane_leg_ran: whether one pytest leg of zone-tool's test-one ran a test.

A leg that ran none is neither ok nor FAIL: pytest's exit 5 (nothing collected), or exit 0 with output that
lane_ran_no_tests reads as no test run (every test skipped, say). The leg's whole output is judged, by the same rule
zone-tool's record uses.
"""
from lane_ran_no_tests import lane_ran_no_tests


def lane_leg_ran(rc: int, lines: list[str]) -> bool:
    """Whether the pytest leg that exited rc and printed lines ran a test."""
    return not (rc == 5 or (rc == 0 and lane_ran_no_tests(lines)))
