# codechi:test zut
"""Classify whether one pytest leg ran tests."""

import pytest

import dan.failures.runs as module


@pytest.mark.parametrize("rc, lines, expected", [
    (5, ["2 passed in 0.10s"], False),
    (5, ["3 deselected in 0.01s"], False),
    (0, ["89 skipped in 1.20s"], False),
    (0, ["89 skipped in 1.20s", "bye from atexit"], False),
    (0, ["2 passed, 1 skipped in 0.10s"], True),
    (0, ["89 skipped in 1.20s", "1 xfailed in 0.01s"], True),
    (1, ["89 skipped in 1.20s"], True),
    (0, [], True),
], ids=["exit-five", "deselected", "skipped", "skipped-atexit", "passed", "xfailed", "exit-one", "empty"])
def test_leg_ran(rc, lines, expected):
    assert module.lane_leg_ran(rc, lines) is expected


@pytest.mark.parametrize("rc, lines, expected", [
    (5, ["CODETEAM_RIT_SELECTOR=picks: 0 selected, 3 deselected", "3 deselected in 0.01s"], False),
    (5, ["CCDAN_RIT_SELECTOR=picks: 0 selected, 3 deselected", "3 deselected in 0.01s"], True),
    (5, ["codeteam kinds: group integration: 0 selected, 4 deselected (x)", "4 deselected in 0.01s"], False),
    (5, ["3 deselected in 0.01s"], True),
    (1, ["3 deselected in 0.01s"], False),
], ids=["rit-selector", "rit-selector-ccdan-key", "kinds-group", "filter", "exit-one"])
def test_leg_no_run(rc, lines, expected):
    assert module.lane_leg_no_run(rc, lines) is expected
