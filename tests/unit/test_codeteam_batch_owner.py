import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_batch_owner import batch_owner


ROWS = [{"wo": "one", "zones": ["A", "B"]}, {"wo": "two", "zones": ["B"]},
        {"wo": "three", "zones": ["C"]}]


@pytest.mark.parametrize("zone,expected", [
    pytest.param("B", {"wo": "two", "zones": ["B"]}, id="newest-reaching"),
    pytest.param("D", {"wo": "three", "zones": ["C"]}, id="unknown-zone"),
    pytest.param(None, {"wo": "three", "zones": ["C"]}, id="no-zone"),
])
def test_batch_owner(zone, expected):
    assert batch_owner(ROWS, zone) == expected
