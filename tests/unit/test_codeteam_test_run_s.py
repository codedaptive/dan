import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_test_run_s import test_run_s as measure


@pytest.mark.parametrize("rows, prefix, expected", [
    ([{"step": "tests a", "seconds": 600}, {"name": "tests b", "seconds": 360}, {"step": "compile", "seconds": 5000}], True, 960.0),
    ([{"step": "test", "seconds": 600, "end": 700}, {"name": "test", "seconds": 600, "end": 700}], False, 600.0),
    ([{"step": "test", "seconds": 600, "end": 600}, {"name": "test", "seconds": 300, "end": 900}, {"step": "test", "seconds": 60}], False, 960.0),
], ids=["test-steps", "parallel", "serial-and-unended"])
def test_test_run_s(rows, prefix, expected):
    assert measure(rows, lambda name: name.startswith("tests ") if prefix else name == "test", lambda row: row["seconds"]) == expected
