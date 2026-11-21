import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_entry_priority import entry_priority


@pytest.mark.parametrize("records,severities,expected", [
    pytest.param([{"fixes": ["one"]}], {"one": 1}, 0, id="severity-one"),
    pytest.param([{"fixes": ["two"]}], {"two": 2}, 0, id="severity-two"),
    pytest.param([{"fixes": ["three"]}], {"three": 3}, 2, id="severity-three"),
    pytest.param([], {}, 1, id="no-records"),
    pytest.param([{}, {"fixes": None}], {"one": 1}, 1, id="no-fixes"),
    pytest.param([{"fixes": ["three", "two"]}], {"two": 2, "three": 3}, 0, id="mixed-one-record"),
    pytest.param([{"fixes": ["three"]}, {"fixes": ["two"]}], {"two": 2, "three": 3}, 0, id="mixed-records"),
    pytest.param([{"fixes": ["missing"]}], {}, 1, id="unknown"),
    pytest.param([{"fixes": ["missing", "three"]}], {"three": 3}, 2, id="unknown-and-three"),
    pytest.param([{"slow_fixes": ["one"]}], {"one": 1}, 1, id="slow-fix"),
    pytest.param([{"fixes": ["bad"]}], {"bad": "1"}, 1, id="non-integer"),
    pytest.param([{"fixes": ["bad", "three"]}], {"bad": "1", "three": 3}, 2, id="non-integer-and-three"),
])
def test_entry_priority(records, severities, expected):
    assert entry_priority(records, severities) == expected
