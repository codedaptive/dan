# codechi:test zut
import pytest

from dan.review.attribution import batch_owner


ROWS = [{"wo": "one", "zones": ["A", "B"]}, {"wo": "two", "zones": ["B"]},
        {"wo": "three", "zones": ["C"]}]


@pytest.mark.parametrize("zone,expected", [
    pytest.param("B", {"wo": "two", "zones": ["B"]}, id="newest-reaching"),
    pytest.param("D", {"wo": "three", "zones": ["C"]}, id="unknown-zone"),
    pytest.param(None, {"wo": "three", "zones": ["C"]}, id="no-zone"),
])
def test_batch_owner(zone, expected):
    assert batch_owner(ROWS, zone) == expected
