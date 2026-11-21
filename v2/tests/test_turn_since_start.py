"""turn_since_start (work order up-stagger): a start's first turn has run once its terminal has completed more turns
than when it was started there; a new terminal counts from 0. Unit tests on plain dicts."""
import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.turn_since_start import turn_since_start  # noqa: E402


@pytest.mark.parametrize("record, count, terminal, expected", [
    pytest.param({"start_completion": 4, "start_term": "t1"}, 5, "t1", True, id="same-above"),
    pytest.param({"start_completion": 4, "start_term": "t1"}, 4, "t1", False, id="same-at"),
    pytest.param({"start_completion": 4, "start_term": "t1"}, 1, "t2", True, id="different-one"),
    pytest.param({"start_completion": 4, "start_term": "t1"}, 0, "t2", False, id="different-zero"),
    pytest.param({"start_completion": 0, "start_term": "t1"}, None, "t1", False, id="no-completion"),
    pytest.param({"start_term": "t1"}, 1, "t1", True, id="missing-one"),
    pytest.param({"start_term": "t1"}, 0, "t1", False, id="missing-zero"),
    pytest.param({"start_completion": None, "start_term": "t1"}, 1, "t1", True, id="none-one"),
])
def test_turn_since_start(record, count, terminal, expected):
    assert turn_since_start(record, count, terminal) is expected
