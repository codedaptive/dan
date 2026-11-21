import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_own_plus import own_plus


@pytest.mark.parametrize("plus, own, expected", [
    ({"A/a": {1, 2}, "B/b": {3}}, None, {"A/a": {1, 2}, "B/b": {3}}),
    ({"A/a": {1, 2}, "B/b": {3}, "C/c": {4}}, {"A/a": {2, 9}, "B/b": {8}, "D/d": {5}},
     {"A/a": {2}, "B/b": set(), "C/c": set()}),
], ids=["no-filter", "intersection"])
def test_own_plus(plus, own, expected):
    assert own_plus(plus, own) == expected
