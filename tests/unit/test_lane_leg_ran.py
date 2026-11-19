"""Classify whether one pytest leg ran tests."""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
spec = importlib.util.spec_from_file_location("lane_leg_ran", ROOT / "share" / "lane_leg_ran.py")
module = importlib.util.module_from_spec(spec)
previous = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = previous


@pytest.mark.parametrize("rc, lines, expected", [
    (5, ["2 passed in 0.10s"], False),
    (0, ["89 skipped in 1.20s"], False),
    (0, ["89 skipped in 1.20s", "bye from atexit"], False),
    (0, ["2 passed, 1 skipped in 0.10s"], True),
    (0, ["89 skipped in 1.20s", "1 xfailed in 0.01s"], True),
    (1, ["89 skipped in 1.20s"], True),
    (0, [], True),
], ids=["exit-five", "skipped", "skipped-atexit", "passed", "xfailed", "exit-one", "empty"])
def test_leg_ran(rc, lines, expected):
    assert module.lane_leg_ran(rc, lines) is expected
